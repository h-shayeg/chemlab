import type { components } from "./schema";

export type AuthOut = components["schemas"]["AuthOut"];
export type UserOut = components["schemas"]["UserOut"];
export type WorkspaceOut = components["schemas"]["WorkspaceOut"];
export type GateOut = components["schemas"]["GateOut"];
export type Role = components["schemas"]["Role"];
export type ProjectOut = components["schemas"]["ProjectOut"];
export type ProjectIn = components["schemas"]["ProjectIn"];
export type ProjectPatch = components["schemas"]["ProjectPatch"];
export type PageProjectOut = components["schemas"]["Page_ProjectOut_"];
export type SampleOut = components["schemas"]["SampleOut"];
export type SampleStatus = SampleOut["status"];
export type PageSampleOut = components["schemas"]["Page_SampleOut_"];
export type SynthesisConditions = components["schemas"]["SynthesisConditions"];
export type SampleIn = components["schemas"]["SampleIn"];
export type SamplePatch = components["schemas"]["SamplePatch"];
export type SampleRepeatIn = components["schemas"]["SampleRepeatIn"];
