/** What a link shows depends on who reads it (organization links, "Hỏi
 *  tiếp"), so the viewer is part of the key. Plain module: the server page
 *  seeds the cache under the anonymous key. */
export function shareKey(token: string, viewerId: string | null) {
  return ["shares", token, viewerId ?? "anonymous"] as const;
}
