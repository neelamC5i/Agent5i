"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

// Redirect /planner to /planner/dashboard
export default function PlannerPage() {
  const router = useRouter();

  useEffect(() => {
    router.replace("/planner/dashboard");
  }, [router]);

  return null;
}
