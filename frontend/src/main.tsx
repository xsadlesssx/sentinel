import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { AuthProvider } from "./auth/AuthContext";
import { createAuthClient, createUserManager } from "./auth/oidc";
import { readConfig } from "./config";
import { de } from "./i18n/de";
import "./styles.css";

const container = document.getElementById("root");
if (!container) {
  throw new Error("Wurzelelement #root fehlt in index.html.");
}

const root = createRoot(container);

try {
  const config = readConfig(import.meta.env);
  const client = createAuthClient(createUserManager(config));
  root.render(
    <StrictMode>
      <AuthProvider client={client}>
        <App apiBaseUrl={config.apiBaseUrl} />
      </AuthProvider>
    </StrictMode>,
  );
} catch (error) {
  console.error(error);
  root.render(
    <main className="mx-auto flex min-h-dvh max-w-md items-center p-6">
      <p role="alert">{de.configError}</p>
    </main>,
  );
}
