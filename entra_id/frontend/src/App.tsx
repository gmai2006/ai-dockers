import { useState } from "react";
import { MsalProvider, useMsal, useIsAuthenticated } from "@azure/msal-react";
import { PublicClientApplication } from "@azure/msal-browser";
import { msalConfig, apiRequest } from "./authConfig";

const msalInstance = new PublicClientApplication(msalConfig);

function ProfileContent() {
  const { instance, accounts } = useMsal();
  const isAuthenticated = useIsAuthenticated();
  const [apiResponse, setApiResponse] = useState<string>("");

  const handleLogin = () => {
    instance.loginRedirect(apiRequest);
  };

  const callBackendApi = async () => {
    const response = await instance.acquireTokenSilent({
      ...apiRequest,
      account: accounts[0],
    });

    const res = await fetch(`${import.meta.env.VITE_API_URL}/api/me`, {
      headers: {
        Authorization: `Bearer ${response.accessToken}`,
      },
    });
    setApiResponse(await res.text());
  };

  if (!isAuthenticated) {
    return <button onClick={handleLogin}>Sign in with Entra Local</button>;
  }

  return (
    <div>
      <p>Signed in as: {accounts[0]?.username}</p>
      <button onClick={callBackendApi}>Call Spring Boot API</button>
      {apiResponse && <pre>{apiResponse}</pre>}
    </div>
  );
}

export default function App() {
  return (
    <MsalProvider instance={msalInstance}>
      <ProfileContent />
    </MsalProvider>
  );
}
