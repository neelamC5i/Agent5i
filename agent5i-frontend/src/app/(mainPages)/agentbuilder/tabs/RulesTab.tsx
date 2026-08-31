"use client";
import React from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import AddRules from "../addRules";

interface RulesTabProps {
  parsedData: any;
  setParsedData: (data: any) => void;
}

const RulesTab: React.FC<RulesTabProps> = ({
  parsedData,
  setParsedData
}) => {
  return (
    <div>
      <AddRules setParsedData={setParsedData} />

      {parsedData?.rules?.length === 0 ? (
        <p className="text-gray-500">No Rules added yet.</p>
      ) : (
        <div className="border rounded-lg shadow-sm overflow-hidden">
          <Table className="w-full">
            <TableHeader className="bg-gray-100">
              <TableRow>
                <TableHead className="text-left">Rule Name</TableHead>
                <TableHead className="text-left">Description</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {parsedData?.rules?.map((rule: any, index: number) => (
                <TableRow key={index} className="border-b">
                  <TableCell>{rule.rulename}</TableCell>
                  <TableCell>{rule.ruleDescription}</TableCell>
                  <TableCell align="right">
                    <button
                      className="bg-red-500 text-white px-2 py-1 rounded"
                      onClick={() => {
                        setParsedData((prev: any) => {
                          const updatedRules = (prev.rules || []).filter((_: any, i: number) => i !== index);
                          return {
                            ...prev,
                            rules: updatedRules
                          };
                        });
                      }}
                    >
                      Delete
                    </button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
};

export default RulesTab;