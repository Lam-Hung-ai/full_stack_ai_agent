import type { Metadata } from "next";
import { Suspense } from "react";
import { ResetPasswordForm } from "@/features/auth";

export const metadata: Metadata = { title: "Đặt lại mật khẩu" };

export default function ResetPasswordPage() {
  // useSearchParams (the ?token= from the letter) needs a Suspense boundary.
  return (
    <Suspense>
      <ResetPasswordForm />
    </Suspense>
  );
}
