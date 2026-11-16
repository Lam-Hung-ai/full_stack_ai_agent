/**
 * Chép chữ vào clipboard, trả về false nếu trình duyệt không cho.
 *
 * `navigator.clipboard` chỉ có trong secure context (HTTPS hoặc localhost);
 * mở app qua HTTP bằng IP/tên miền nội bộ thì nó là undefined. Khi đó dùng
 * `document.execCommand("copy")` trên một textarea ẩn: API cũ nhưng vẫn chạy
 * trên HTTP ở các trình duyệt phổ biến.
 */
export async function copyText(text: string): Promise<boolean> {
  if (window.isSecureContext && navigator.clipboard) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Bị chặn quyền: thử cách cũ bên dưới.
    }
  }
  return copyWithExecCommand(text);
}

function copyWithExecCommand(text: string) {
  const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  // Gắn vào trong dialog đang mở: focus trap của dialog kéo focus về nếu
  // textarea nằm ngoài, làm mất vùng chọn và không chép được gì.
  const container = previousFocus?.closest<HTMLElement>("[role='dialog']") ?? document.body;

  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.top = "0";
  textarea.style.left = "-9999px";
  textarea.style.opacity = "0";
  container.appendChild(textarea);
  textarea.select();
  textarea.setSelectionRange(0, text.length);

  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch {
    copied = false;
  }
  container.removeChild(textarea);
  previousFocus?.focus();
  return copied;
}
