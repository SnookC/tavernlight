import { Fragment } from "react";

const SAID_HARDER = /\*([^*\s][^*]*?)\*/g;

/** Text as somebody would say it: what stands between two asterisks is leaned on a little. */
export function Told({ children }: { children: string }) {
  const parts = children.split(SAID_HARDER);
  if (parts.length === 1) return <>{children}</>;
  return <>{parts.map((part, index) => index % 2 ? <em key={index}>{part}</em> : <Fragment key={index}>{part}</Fragment>)}</>;
}
