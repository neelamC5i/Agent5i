"use client";
import { useSearchParams } from "next/navigation";
import { Resetpass } from "./Resetpass";
import { Suspense } from "react";

function ResetPage() {
  const searchParams = useSearchParams();
  const userId = searchParams?.get("uid") || "0";
  const token = searchParams?.get("token") || "0";
  return (
    <div className="w-full text-xl">
      <Resetpass token={token} userId={userId} />
    </div>
  );
}

export default function Page() {
  return (
    <Suspense>
      <ResetPage />
    </Suspense>
  );
}
