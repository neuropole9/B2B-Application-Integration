import { useEffect, useRef } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";

const quotationAppUrl =
  import.meta.env.VITE_QUOTATIONS_APP_URL || "http://localhost:5174";

export default function QuotationsWorkspace() {
  const iframeRef = useRef<HTMLIFrameElement>(null);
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

  return (
    <iframe
      ref={iframeRef}
      className="quotation-application-frame"
      title="AlphaNumeric Quotation Studio"
      src={quotationAppUrl}
      referrerPolicy="strict-origin-when-cross-origin"
    />
  );
}
