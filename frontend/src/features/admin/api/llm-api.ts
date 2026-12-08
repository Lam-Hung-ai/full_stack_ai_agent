import {
  llmAdministrationCreateConnection,
  llmAdministrationCreateModel,
  llmAdministrationDeleteConnection,
  llmAdministrationDeleteModel,
  llmAdministrationListAssignments,
  llmAdministrationListConnections,
  llmAdministrationListModels,
  llmAdministrationListProviders,
  llmAdministrationSetAssignment,
  llmAdministrationTestModel,
  llmAdministrationUpdateConnection,
  llmAdministrationUpdateModel,
} from "@/generated/api/hooks/llm-administration/llm-administration";
import type {
  LlmConnectionCreate,
  LlmConnectionUpdate,
  LlmModelCreate,
  LlmModelUpdate,
} from "../types/llm.types";

export function getProviders(signal?: AbortSignal) {
  return llmAdministrationListProviders({ signal });
}

export function getConnections(signal?: AbortSignal) {
  return llmAdministrationListConnections({ signal });
}

export function createConnection(input: LlmConnectionCreate) {
  return llmAdministrationCreateConnection(input);
}

export function updateConnection(connectionId: string, input: LlmConnectionUpdate) {
  return llmAdministrationUpdateConnection(connectionId, input);
}

export function deleteConnection(connectionId: string) {
  return llmAdministrationDeleteConnection(connectionId);
}

export function getModels(signal?: AbortSignal) {
  return llmAdministrationListModels({ signal });
}

export function createModel(input: LlmModelCreate) {
  return llmAdministrationCreateModel(input);
}

export function updateModel(modelId: string, input: LlmModelUpdate) {
  return llmAdministrationUpdateModel(modelId, input);
}

export function deleteModel(modelId: string) {
  return llmAdministrationDeleteModel(modelId);
}

export function testModel(modelId: string) {
  return llmAdministrationTestModel(modelId);
}

export function getAssignments(signal?: AbortSignal) {
  return llmAdministrationListAssignments({ signal });
}

export function setAssignment(purpose: string, modelIds: string[]) {
  return llmAdministrationSetAssignment(purpose, { model_ids: modelIds });
}
