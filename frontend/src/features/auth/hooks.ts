import { useContext } from "react";
import { type Session, SessionContext } from "./SessionProvider";

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (session === null) {
    throw new Error("useSession must be used within SessionProvider");
  }
  return session;
}
