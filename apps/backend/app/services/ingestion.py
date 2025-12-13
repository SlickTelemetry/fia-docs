from __future__ import annotations

import base64
import hashlib
import logging
import re
import shutil
import tempfile
import asyncio
import mimetypes
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from tempfile import SpooledTemporaryFile
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import UploadFile
from unstructured.documents.elements import Image as UnstructuredImage
from unstructured.documents.elements import Table as UnstructuredTable
from unstructured.partition.docx import partition_docx
from unstructured.partition.pdf import partition_pdf

from ..core.config import settings
from .storage import DocumentStorage, StoredObject

logger = logging.getLogger(__name__)


def _cleanup_unstructured_figures() -> None:
    """Remove residual figure exports created by unstructured's hi-res partitioner."""
    figures_dir = Path("figures")
    if figures_dir.exists() and figures_dir.is_dir():
        try:
            shutil.rmtree(figures_dir)
        except Exception:
            logger.debug("Failed to remove residual figures directory", exc_info=True)


@dataclass
class PersistedDocument:
    uri: str
    sha256: str
    size_bytes: int
    object_name: str


@dataclass
class LayoutElement:
    id: str
    type: str
    text: str | None
    page_number: int | None
    coordinates: List[Dict[str, float]] | None
    parent_id: str | None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TableArtifact:
    element_id: str
    page_number: int | None
    html: str | None
    text_preview: str | None
    bytes_data: bytes | None
    storage_uri: str | None = None


@dataclass
class ImageArtifact:
    element_id: str
    page_number: int | None
    coordinates: List[Dict[str, float]] | None
    mime_type: str | None
    preview_base64: str | None
    bytes_size: int | None
    bytes_data: bytes | None
    storage_uri: str | None = None


@dataclass
class ExtractedDocument:
    text: str
    word_count: int
    character_count: int
    layout_elements: List[LayoutElement] = field(default_factory=list)
    tables: List[TableArtifact] = field(default_factory=list)
    images: List[ImageArtifact] = field(default_factory=list)


class IngestionService:
    """Handles file validation, storage, and text extraction."""

    allowed_extensions = {".pdf", ".docx", ".txt", ".html", ".md"}

    def __init__(self, storage: DocumentStorage) -> None:
        self._storage = storage

    def validate(self, upload: UploadFile) -> None:
        extension = Path(upload.filename).suffix.lower()
        if extension not in self.allowed_extensions:
            raise ValueError(f"Unsupported file extension: {extension}")
        if not upload.content_type or upload.content_type not in settings.allowed_mime_types:
            raise ValueError(f"Unsupported MIME type: {upload.content_type}")

    async def persist(self, upload: UploadFile, document_id: str) -> PersistedDocument:
        hasher = hashlib.sha256()
        size = 0
        filename = upload.filename or ""
        extension = Path(filename).suffix.lower()
        object_name = f"{document_id}{extension}"
        metadata = {"original-filename": filename or document_id}

        tmp_file = SpooledTemporaryFile(max_size=10 * 1024 * 1024)
        try:
            while chunk := await upload.read(8192):
                tmp_file.write(chunk)
                hasher.update(chunk)
                size += len(chunk)
            tmp_file.seek(0)
            uri = await self._storage.store(
                tmp_file,
                object_name=object_name,
                content_type=upload.content_type,
                metadata=metadata,
            )
        finally:
            tmp_file.close()
        await upload.close()
        return PersistedDocument(
            uri=uri,
            sha256=hasher.hexdigest(),
            size_bytes=size,
            object_name=object_name,
        )

    async def persist_from_local(self, source: Path, document_id: str) -> PersistedDocument:
        filename = source.name
        extension = source.suffix.lower()
        object_name = f"{document_id}{extension}"
        metadata = {"original-filename": filename}
        hasher = hashlib.sha256()
        size = 0
        tmp_file = SpooledTemporaryFile(max_size=10 * 1024 * 1024)
        try:
            with source.open("rb") as handle:
                while chunk := handle.read(8192):
                    tmp_file.write(chunk)
                    hasher.update(chunk)
                    size += len(chunk)
            tmp_file.seek(0)
            uri = await self._storage.store(
                tmp_file,
                object_name=object_name,
                content_type=None,
                metadata=metadata,
            )
        finally:
            tmp_file.close()

        return PersistedDocument(
            uri=uri,
            sha256=hasher.hexdigest(),
            size_bytes=size,
            object_name=object_name,
        )

    def extract_document(self, uri: str, *, document_id: str | None = None) -> ExtractedDocument:
        source_path = self._resolve_local_path(uri)
        extension = source_path.suffix.lower()

        if extension in {".txt", ".md", ".html", ".htm"}:
            text = source_path.read_text(encoding="utf-8", errors="ignore")
            return ExtractedDocument(
                text=text,
                word_count=len(text.split()),
                character_count=len(text),
            )

        if extension == ".pdf":
            return self._extract_from_pdf(source_path, document_id=document_id)
        if extension == ".docx":
            return self._extract_from_docx(source_path, document_id=document_id)

        # Fallback to generic text extraction
        text = source_path.read_text(encoding="utf-8", errors="ignore")
        return ExtractedDocument(
            text=text,
            word_count=len(text.split()),
            character_count=len(text),
        )

    def extract_text(self, uri: str) -> str:
        """Backward-compatible wrapper returning only plain text."""
        return self.extract_document(uri).text

    async def list_staged_documents(self) -> list[StoredObject]:
        return await self._storage.list()

    def _resolve_local_path(self, uri: str) -> Path:
        try:
            path = self._storage.get_local_path(uri)
        except AttributeError:
            parsed = urlparse(uri)
            if parsed.scheme in ("", "file"):
                path = Path(parsed.path)
            else:
                raise NotImplementedError(
                    "Only filesystem-backed storage is supported for text extraction at this time."
                ) from None
        except ValueError as exc:
            raise FileNotFoundError(str(exc)) from exc
        if not path.exists():
            raise FileNotFoundError(f"Document not found at {path}")
        return path

    def _extract_from_pdf(self, path: Path, document_id: str | None = None) -> ExtractedDocument:
        layout_elements: list[LayoutElement] = []
        tables: list[TableArtifact] = []
        images: list[ImageArtifact] = []

        tmp_dir = tempfile.mkdtemp(prefix="pdf_artifacts_")
        try:
            try:
                elements = partition_pdf(
                    filename=str(path),
                    strategy="hi_res",
                    infer_table_structure=True,
                    extract_images_in_pdf=True,
                    extract_image_block_types=["Image", "Table"],
                    extract_images_in_pdf_dir=tmp_dir,
                    include_page_breaks=False,
                    ocr_languages="eng",
                )
            except Exception as exc:
                logger.warning("partition_pdf failed; retrying with fast strategy", exc_info=exc)
                try:
                    elements = partition_pdf(
                        filename=str(path),
                        strategy="fast",
                        infer_table_structure=False,
                        extract_images_in_pdf=False,
                        include_page_breaks=False,
                        ocr_languages="eng",
                    )
                except Exception as fallback_exc:
                    logger.warning(
                        "partition_pdf fast strategy failed; using sanitized plain text",
                        exc_info=fallback_exc,
                    )
                    text = self._sanitize_pdf_text(
                        path.read_text(encoding="utf-8", errors="ignore")
                    )
                    return ExtractedDocument(
                        text=text,
                        word_count=len(text.split()),
                        character_count=len(text),
                    )

            text_fragments: list[str] = []
            artifact_index = 0

            for element in elements:
                element_id = str(uuid4())
                metadata = getattr(element, "metadata", None)
                page_number = getattr(metadata, "page_number", None)
                coords = self._coordinates_from_metadata(metadata)
                parent_id = getattr(metadata, "parent_id", None)

                element_text = getattr(element, "text", None)
                if element_text:
                    text_fragments.append(element_text.strip())

                layout_elements.append(
                    LayoutElement(
                        id=element_id,
                        type=element.__class__.__name__,
                        text=element_text,
                        page_number=page_number,
                        coordinates=coords,
                        parent_id=parent_id,
                        metadata=self._element_metadata_snapshot(metadata),
                    )
                )

                if isinstance(element, UnstructuredTable):
                    html = getattr(metadata, "text_as_html", None)
                    tables.append(
                        TableArtifact(
                            element_id=element_id,
                            page_number=page_number,
                            html=html,
                            text_preview=(element_text or "")[:500],
                            bytes_data=(html or "").encode("utf-8") if html else None,
                        )
                    )

                if isinstance(element, UnstructuredImage) or getattr(metadata, "image_path", None):
                    image_info = self._load_image_artifact(
                        element_id=element_id,
                        metadata=metadata,
                        temp_dir=tmp_dir,
                        artifact_index=artifact_index,
                    )
                    if image_info:
                        artifact_index += 1
                        images.append(
                            ImageArtifact(
                                element_id=element_id,
                                page_number=page_number,
                                coordinates=coords,
                                mime_type=image_info["mime_type"],
                                preview_base64=image_info["preview"],
                                bytes_size=image_info["size"],
                                bytes_data=image_info["bytes"],
                            )
                        )

            text = "\n\n".join(fragment for fragment in text_fragments if fragment)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            _cleanup_unstructured_figures()

        return ExtractedDocument(
            text=text,
            word_count=len(text.split()),
            character_count=len(text),
            layout_elements=layout_elements,
            tables=tables,
            images=images,
        )

    def _sanitize_pdf_text(self, raw_text: str) -> str:
        """Remove PDF headers and non-printable noise from plain-text fallback."""
        if not raw_text:
            return ""
        cleaned = raw_text
        # Drop leading PDF header objects to avoid summaries starting with %PDF-1.x blobs.
        cleaned = re.sub(r"(?is)^%PDF-[0-9.]+.*?endobj", " ", cleaned, count=1)
        # Strip control characters.
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", cleaned)
        # Collapse excessive whitespace while keeping paragraph breaks.
        lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
        if lines:
            cleaned = "\n\n".join(lines)
        return cleaned.strip()

    def _extract_from_docx(self, path: Path, document_id: str | None = None) -> ExtractedDocument:
        layout_elements: list[LayoutElement] = []
        tables: list[TableArtifact] = []
        images: list[ImageArtifact] = []

        tmp_dir = tempfile.mkdtemp(prefix="docx_artifacts_")
        try:
            try:
                elements = partition_docx(
                    filename=str(path),
                    extract_image_block_types=["Image", "Table"],
                    infer_table_structure=True,
                )
            except Exception as exc:
                logger.warning("partition_docx failed; falling back to plain text", exc_info=exc)
                text = path.read_text(encoding="utf-8", errors="ignore")
                return ExtractedDocument(
                    text=text,
                    word_count=len(text.split()),
                    character_count=len(text),
                )

            text_fragments: list[str] = []
            artifact_index = 0
            for element in elements:
                element_id = str(uuid4())
                metadata = getattr(element, "metadata", None)
                page_number = getattr(metadata, "page_number", None)
                coords = self._coordinates_from_metadata(metadata)
                parent_id = getattr(metadata, "parent_id", None)
                element_text = getattr(element, "text", None)
                if element_text:
                    text_fragments.append(element_text.strip())

                layout_elements.append(
                    LayoutElement(
                        id=element_id,
                        type=element.__class__.__name__,
                        text=element_text,
                        page_number=page_number,
                        coordinates=coords,
                        parent_id=parent_id,
                        metadata=self._element_metadata_snapshot(metadata),
                    )
                )

                if isinstance(element, UnstructuredTable):
                    html = getattr(metadata, "text_as_html", None)
                    tables.append(
                        TableArtifact(
                            element_id=element_id,
                            page_number=page_number,
                            html=html,
                            text_preview=(element_text or "")[:500],
                            bytes_data=(html or "").encode("utf-8") if html else None,
                        )
                    )

                if isinstance(element, UnstructuredImage) or getattr(metadata, "image_path", None):
                    image_info = self._load_image_artifact(
                        element_id=element_id,
                        metadata=metadata,
                        temp_dir=tmp_dir,
                        artifact_index=artifact_index,
                    )
                    if image_info:
                        artifact_index += 1
                        images.append(
                            ImageArtifact(
                                element_id=element_id,
                                page_number=page_number,
                                coordinates=coords,
                                mime_type=image_info["mime_type"],
                                preview_base64=image_info["preview"],
                                bytes_size=image_info["size"],
                                bytes_data=image_info["bytes"],
                            )
                        )

            text = "\n\n".join(fragment for fragment in text_fragments if fragment)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            _cleanup_unstructured_figures()

        return ExtractedDocument(
            text=text,
            word_count=len(text.split()),
            character_count=len(text),
            layout_elements=layout_elements,
            tables=tables,
            images=images,
        )

    def _coordinates_from_metadata(self, metadata: Any | None) -> List[Dict[str, float]] | None:
        coordinates = getattr(metadata, "coordinates", None)
        if not coordinates:
            return None
        points = getattr(coordinates, "points", None)
        if not points:
            return None
        try:
            return [{"x": float(point.x), "y": float(point.y)} for point in points]
        except AttributeError:
            return None

    def _element_metadata_snapshot(self, metadata: Any | None) -> Dict[str, Any]:
        if metadata is None:
            return {}
        snapshot: Dict[str, Any] = {}
        for key in [
            "section",
            "id",
            "parent_id",
            "category",
            "text_as_html",
            "image_path",
            "image_xres",
            "image_yres",
            "image_width",
            "image_height",
            "last_modified",
        ]:
            value = getattr(metadata, key, None)
            if value is not None:
                if hasattr(value, "isoformat"):
                    snapshot[key] = value.isoformat()
                else:
                    snapshot[key] = value
        return snapshot

    def _load_image_artifact(
        self,
        *,
        element_id: str,
        metadata: Any | None,
        temp_dir: str,
        artifact_index: int,
    ) -> Optional[Dict[str, Any]]:
        image_bytes: bytes | None = None
        mime_type: str | None = None

        if metadata is not None:
            base64_payload = getattr(metadata, "image_base64", None)
            if base64_payload:
                try:
                    image_bytes = base64.b64decode(base64_payload)
                except Exception:  # noqa: BLE001
                    image_bytes = None
            path_hint = getattr(metadata, "image_path", None)
            if not image_bytes and path_hint:
                candidate = Path(path_hint)
                if not candidate.is_absolute():
                    candidate = Path(temp_dir) / candidate
                if candidate.exists():
                    image_bytes = candidate.read_bytes()

            mime_type = getattr(metadata, "image_mime_type", None)

        if image_bytes is None:
            return None

        preview = base64.b64encode(image_bytes).decode("ascii") if image_bytes else None

        return {
            "element_id": element_id,
            "preview": preview,
            "size": len(image_bytes),
            "mime_type": mime_type or "image/png",
            "bytes": image_bytes,
        }

    def store_artifact_bytes(
        self,
        data: bytes,
        *,
        document_id: str,
        kind: str,
        extension: str | None = None,
        content_type: str | None = None,
        metadata: Optional[Dict[str, str]] = None,
    ) -> str:
        file_extension = extension or self._guess_extension(content_type)
        if file_extension and not file_extension.startswith("."):
            file_extension = f".{file_extension}"
        object_name = f"{document_id}/artifacts/{kind}/{uuid4().hex}{file_extension or ''}"

        async def _store() -> str:
            buffer = BytesIO(data)
            return await self._storage.store(
                buffer,
                object_name=object_name,
                content_type=content_type,
                metadata=metadata,
            )

        return asyncio.run(_store())

    def _guess_extension(self, mime_type: str | None) -> str | None:
        if not mime_type:
            return None
        extension = mimetypes.guess_extension(mime_type)
        if extension:
            return extension.lstrip(".")
        return None
