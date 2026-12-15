import type { Role } from "../api/types";

export function canEdit(role: Role | undefined): boolean {
  return role === "owner" || role === "admin" || role === "member";
}

export function canDelete(role: Role | undefined): boolean {
  return role === "owner" || role === "admin";
}
