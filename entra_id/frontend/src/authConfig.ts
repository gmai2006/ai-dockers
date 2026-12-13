import { Configuration } from "@azure/msal-browser";

const tenantId = import.meta.env.VITE_ENTRA_TENANT_ID;

export const msalConfig: Configuration = {
  auth: {
    clientId: import.meta.env.VITE_ENTRA_CLIENT_ID,
    authority: `https://localhost:8443/${tenantId}`,
    knownAuthorities: ["localhost:8443"],
    redirectUri: "http://localhost:5173",
  },
  cache: {
    cacheLocation: "sessionStorage",
  },
};

export const apiRequest = {
  scopes: [import.meta.env.VITE_API_SCOPE],
};
