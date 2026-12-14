import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";

const quotationAppUrl =
  import.meta.env.VITE_QUOTATIONS_APP_URL || "http://localhost:5174";

export default function QuotationsWorkspace() {
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const [frontendStatus, setFrontendStatus] = useState<"checking" | "ready" | "unavailable">("checking");
  const location = useLocation();
  const navigate = useNavigate();
  const { workspace = "lighting" } = useParams();
  const returnToState = location.state?.returnTo;
  const returnTo =
    typeof returnToState === "string" &&
    returnToState.startsWith(`/app/${workspace}/`)
      ? returnToState
      : `/app/${workspace}/dashboard`;
  const quotationOrigin = new URL(quotationAppUrl, window.location.href).origin;
  const frameUrl = new URL(quotationAppUrl, window.location.href);
  frameUrl.searchParams.set("b2b-session", "1");

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => {
      controller.abort();
      setFrontendStatus("unavailable");
    }, 5000);
    fetch(new URL("/b2b-quotation-session.txt", quotationOrigin), {
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      signal: controller.signal,
    }).then(async (response) => {
      const ready = response.ok && (await response.text()).trim() === "quotation-b2b-session-v1";
      if (!controller.signal.aborted) setFrontendStatus(ready ? "ready" : "unavailable");
    }).catch(() => {
      if (!controller.signal.aborted) setFrontendStatus("unavailable");
    }).finally(() => window.clearTimeout(timeout));
    return () => {
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [quotationOrigin]);

  useEffect(() => {
    const handleMessage = (event: MessageEvent) => {
      if (
        event.origin !== quotationOrigin ||
        event.source !== iframeRef.current?.contentWindow ||
        !event.data ||
        typeof event.data !== "object" ||
        event.data.type !== "B2B_QUOTATIONS_BACK"
      ) {
        return;
      }

      navigate(returnTo, { replace: true });
    };

    window.addEventListener("message", handleMessage);
    return () => window.removeEventListener("message", handleMessage);
  }, [navigate, quotationOrigin, returnTo]);

  if (frontendStatus === "checking") return null;
  if (frontendStatus === "unavailable") {
    return <p role="alert">Quotation Studio could not verify the integrated frontend. Refresh to retry.</p>;
  }

  return (
    <iframe
      ref={iframeRef}
      className="quotation-application-frame"
      title="AlphaNumeric Quotation Studio"
      src={frameUrl.href}
      referrerPolicy="strict-origin-when-cross-origin"
    />
  );
}
