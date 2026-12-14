import { useAuth } from "../../b2bSession";
import { useEffect, useRef, useState } from "react";

const PINGO_ORIGIN = "http://localhost:8081";
const BACK_TO_HOME_MESSAGE = "alphanumeric:pingo:back-to-home";
const AUTH_REQUEST_MESSAGE = "alphanumeric:pingo:auth-request";
const AUTH_TOKEN_MESSAGE = "alphanumeric:pingo:auth-token";
const AUTH_ERROR_MESSAGE = "alphanumeric:pingo:auth-error";

function messageType(value: unknown): string | undefined {
  return (
    typeof value === "object" &&
    value !== null &&
    "type" in value &&
    typeof value.type === "string"
  ) ? value.type : undefined;
}

export default function OriginalPingoScreensFrame({
  onBack,
}: {
  onBack: () => void;
}) {
  const frameRef = useRef<HTMLIFrameElement>(null);
  const { getToken } = useAuth();
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void getToken().then(() => {
      if (active) setReady(true);
    }).catch((reason: unknown) => {
      if (active) setError(reason instanceof Error ? reason.message : "Could not verify the B2B session.");
    });
    return () => { active = false; };
  }, [getToken]);

  useEffect(() => {
    function handleMessage(event: MessageEvent<unknown>) {
      if (event.origin !== PINGO_ORIGIN || event.source !== frameRef.current?.contentWindow) return;
      const type = messageType(event.data);
      if (type === BACK_TO_HOME_MESSAGE) {
        onBack();
        return;
      }
      if (type !== AUTH_REQUEST_MESSAGE) return;

      void getToken().then((token) => {
        frameRef.current?.contentWindow?.postMessage(
          token
            ? { type: AUTH_TOKEN_MESSAGE, token }
            : { type: AUTH_ERROR_MESSAGE, detail: "An active B2B sign-in is required to load the default signature." },
          event.origin
        );
      }).catch(() => {
        frameRef.current?.contentWindow?.postMessage(
          { type: AUTH_ERROR_MESSAGE, detail: "Could not verify the B2B sign-in for the default signature." },
          event.origin
        );
      });
    }

    window.addEventListener("message", handleMessage);
    return () => window.removeEventListener("message", handleMessage);
  }, [getToken, onBack]);

  if (error) return <p role="alert">{error}</p>;
  if (!ready) return null;
  return (
    <iframe
      ref={frameRef}
      title="Original Pingo Screens"
      src={`${PINGO_ORIGIN}/`}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 10000,
        width: "100vw",
        height: "100vh",
        border: 0,
      }}
    />
  );
}
