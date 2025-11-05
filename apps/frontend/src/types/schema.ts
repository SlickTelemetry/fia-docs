export interface SchemaField {
  name: string;
  type: string;
  title?: string | null;
  category?: string | null;
  description?: string | null;
  sample_value?: unknown;
  nullable?: boolean | null;
  required?: boolean | null;
  format?: string | null;
  unit?: string | null;
  enum_values?: unknown[] | null;
  items?: SchemaField | null;
  properties?: SchemaField[] | null;
  source_section?: string | null;
  regex?: string | null;
}

export interface SchemaVariant {
  schema_id: string;
  title: string;
  confidence: number;
  document_id?: string | null;
  document_label?: string | null;
  fields: SchemaField[];
}
