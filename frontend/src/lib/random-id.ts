/**
 * Một id ngẫu nhiên 128 bit dạng hex, cho khoá cục bộ (tệp đang tải lên…).
 *
 * `crypto.randomUUID` chỉ có trong secure context (HTTPS hoặc localhost): mở app
 * qua HTTP bằng IP nội bộ thì nó là undefined và đính kèm tệp hỏng lặng lẽ.
 * `crypto.getRandomValues` có ở mọi nơi.
 */
export function randomId(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}
