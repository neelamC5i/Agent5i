import React from "react";
import { Badge } from "@/components/ui/badge";

interface StatusBadgeProps {
  status: string;
}

const StatusBadge = ({ status }: StatusBadgeProps) => {
  switch (status) {
    case "approved":
      return <Badge className="bg-green-500 hover:bg-green-600 p-1 rounded-lg">Approved</Badge>;
    case "rejected":
      return <Badge className="bg-red-500 hover:bg-red-600 p-1 rounded-lg">Rejected</Badge>;
    case "pending":
      return <Badge className="bg-amber-500 hover:bg-amber-600 p-1 rounded-lg">Under Review</Badge>;
    default:
      return <Badge>Unknown</Badge>;
  }
};

export default StatusBadge;
