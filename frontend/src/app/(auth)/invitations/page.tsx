import type { Metadata } from "next";
import { Suspense } from "react";
import { InvitationScreen } from "@/features/organizations";

export const metadata: Metadata = { title: "Lời mời tham gia tổ chức" };

export default function InvitationPage() {
  // useSearchParams (the ?token= from the letter) needs a Suspense boundary.
  return (
    <Suspense>
      <InvitationScreen />
    </Suspense>
  );
}
