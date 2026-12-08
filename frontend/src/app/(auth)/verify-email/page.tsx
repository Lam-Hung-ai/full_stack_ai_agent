import type { Metadata } from "next";
import { Suspense } from "react";
import { VerifyEmailScreen } from "@/features/auth";

export const metadata: Metadata = { title: "Xác minh email" };

export default function VerifyEmailPage() {
  // useSearchParams (the ?token= from the letter) needs a Suspense boundary.
  return (
    <Suspense>
      <VerifyEmailScreen />
    </Suspense>
  );
}
