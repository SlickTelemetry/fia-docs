import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";
import { defineConfig, loadEnv } from "vite";
export default defineConfig(({ mode }) => {
    const env = loadEnv(mode, process.cwd(), "");
    return {
        plugins: [react()],
        resolve: {
            alias: {
                "@ai-doc/common": fileURLToPath(new URL("../../packages/common/src", import.meta.url))
            }
        },
        server: {
            port: 5173,
            strictPort: true
        },
        define: {
            __API_BASE_URL__: JSON.stringify(env.VITE_API_BASE_URL || "http://localhost:8000/api/v1")
        },
        build: {
            outDir: "dist",
            sourcemap: true
        }
    };
});
