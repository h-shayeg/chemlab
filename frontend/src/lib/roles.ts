import type { Role } from "../api/types";

export function canEdit(role: Role | undefined): boolean {
  return role === "owner" || role === "admin" || role === "member";
}

/** The owner manages everyone else; an admin manages members and viewers. */
export function canManage(actor: Role | undefined, target: Role): boolean {
  if (actor === "owner") {
    return target !== "owner";
  }
  return actor === "admin" && (target === "member" || target === "viewer");
}

export function canDelete(role: Role | undefined): boolean {
  return role === "owner" || role === "admin";
}
