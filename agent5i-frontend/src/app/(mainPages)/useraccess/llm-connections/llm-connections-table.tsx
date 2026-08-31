"use client";

import React, { useState, useEffect } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
// import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Search, Loader2, CheckCircle } from "lucide-react";
import { useToast } from "@/hooks/use-toast";

import { LLMConnection, modelOptions } from "./types";
import { AddEditConnectionModal } from "./add-edit-connection-modal";
import { DeleteConnectionDialog } from "./delete-connection-dialog";
import { deleteLLMConnection, getLLMDetails } from "@/app/services/profile";
import { CrossCircledIcon } from "@radix-ui/react-icons";
import { cookieUtils } from "@/lib/cookieUtils";

const LLMConnectionsTable: React.FC = () => {
  const [connections, setConnections] = useState<LLMConnection[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [currentConnection, ] = useState<LLMConnection | null>(null);
  const { toast } = useToast();

  // Fetch LLM connections when component mounts
  useEffect(() => {
    const fetchConnections = async () => {
      try {
        setLoading(true);
        const data = await getLLMDetails();
        if (data?.status === "success") {
          setConnections(data?.data);
          cookieUtils.setJSON("llmConnections", data?.data);
          setError(null);
        }
      } catch (err) {
        setError("Failed to load LLM connections");
        toast({
          title: "Error",
          description: "Could not fetch LLM connections",
          variant: "destructive"
        });
      } finally {
        setLoading(false);
      }
    };

    fetchConnections();
  }, [toast]);

  const filteredConnections = connections?.filter((conn) => conn.name.toLowerCase().includes(searchTerm.toLowerCase()));

  // const openAddModal = () => {
  //   setCurrentConnection(null);
  //   setIsAddModalOpen(true);
  //   // Ensure search term is not being affected
  //   event?.preventDefault?.();
  // };

  // const openEditModal = (connection: LLMConnection) => {
  //   // Make sure we're working with a deep copy of the connection to avoid reference issues
  //   setCurrentConnection({ ...connection });
  //   setIsEditModalOpen(true);
  // };

  // const openDeleteDialog = (connection: LLMConnection) => {
  //   setCurrentConnection(connection);
  //   setIsDeleteDialogOpen(true);
  // };

  const handleAddConnection = (newConnectionData: any) => {
    if (newConnectionData?.status === "success" && newConnectionData?.data) {
      const newConnection = newConnectionData.data;
      setConnections((prev) => [...prev, newConnection]);
      cookieUtils.setJSON("llmConnections", [...connections, newConnection]);
      setIsAddModalOpen(false);
      toast({
        title: "Connection Added",
        description: `${newConnection.name} connection has been added successfully.`,
        variant: "success"
      });
    } else {
      toast({
        title: "Error",
        description: `Failed to add connection properly ${newConnectionData?.data}`,
        variant: "destructive"
      });
    }
  };

  const handleEditConnection = (updatedConnection: LLMConnection) => {
    if (updatedConnection) {
      setConnections((prev) => prev.map((conn) => (conn.id === updatedConnection.id ? updatedConnection : conn)));
      cookieUtils.setJSON("llmConnections", connections.map((conn) => (conn.id === updatedConnection.id ? updatedConnection : conn))); 
      setIsEditModalOpen(false);
      toast({
        title: "Connection Updated",
        description: `${updatedConnection.name} connection has been updated successfully.`,
        variant: "success"
      });
    } else {
      toast({
        title: "Error",
        description: "Failed to update connection properly",
        variant: "destructive"
      });
    }
  };

  const handleDeleteConnection = async (connection: LLMConnection) => {
    if (!connection || !connection.id) {
      toast({
        title: "Error",
        description: "Invalid connection data",
        variant: "destructive"
      });
      return;
    }

    try {
      const id = typeof connection.id === "string" ? parseInt(connection.id, 10) : connection.id;
      const response = await deleteLLMConnection(id);

      if (response?.status === "success") {
        setConnections((prev) => prev.filter((conn) => conn.id !== connection.id));
        cookieUtils.setJSON("llmConnections", connections.filter((conn) => conn.id !== connection.id));
        setIsDeleteDialogOpen(false);
        toast({
          title: "Connection Deleted",
          description: `${connection.name} connection has been deleted.`,
          variant: "success"
        });
      } else {
        throw new Error(response?.message || "Failed to delete connection");
      }
    } catch (error) {
      toast({
        title: "Error",
        description: error instanceof Error ? error.message : "Failed to delete connection",
        variant: "destructive"
      });
    }
  };

  return (
    <Card className="w-full">
      <CardHeader>
        <CardTitle>LLM Connections</CardTitle>
        <CardDescription>Manage your LLM API connections and credentials</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex justify-between items-center mb-6">
          <div className="relative w-72">
            <Search className="absolute left-2 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search models..."
              className="pl-8"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>

          {/* <Button type="button" onClick={openAddModal}>
            <Plus className="mr-2 h-4 w-4" /> Add Connection
          </Button> */}
        </div>

        <div className="rounded-md border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Provider</TableHead>
                <TableHead>Name</TableHead>
                <TableHead>Model Name</TableHead>

                <TableHead>Status</TableHead>
                <TableHead>Created Date</TableHead>
                {/* <TableHead className="text-right">Actions</TableHead> */}
              </TableRow>
            </TableHeader>
            <TableBody>
              {loading ? (
                <TableRow>
                  <TableCell colSpan={6} className="h-24 text-center">
                    <div className="flex justify-center items-center">
                      <Loader2 className="h-6 w-6 animate-spin mr-2" />
                      <span>Loading connections...</span>
                    </div>
                  </TableCell>
                </TableRow>
              ) : error ? (
                <TableRow>
                  <TableCell colSpan={6} className="h-24 text-center text-red-500">
                    {error}
                  </TableCell>
                </TableRow>
              ) : filteredConnections.length > 0 ? (
                filteredConnections.map((connection) => (
                  <TableRow key={connection.id}>
                    <TableCell>
                      <div className="flex items-center space-x-2">
                        <img
                          src={
                            modelOptions.find((model) => model.name === connection.provider)?.icon ||
                            modelOptions.find((model) => model.name === "Other")?.icon
                          }
                          alt={connection.name}
                          className="h-8 w-8 object-contain"
                        />
                        <span>{connection.provider}</span>
                      </div>
                    </TableCell>

                    <TableCell className="font-medium">{connection.name}</TableCell>
                    <TableCell className="font-medium">{connection.model_name}</TableCell>

                    <TableCell>
                      <Badge variant={connection.is_active ? "success" : "failure"} className="flex items-center">
                        {connection.is_active ? <CheckCircle /> : <CrossCircledIcon width="24" height="24" />}
                      </Badge>
                    </TableCell>
                    <TableCell>{new Date(connection.created_at).toLocaleDateString()}</TableCell>
                    {/* <TableCell className="text-right">
                      <div className="flex justify-end gap-2">
                        <Button variant="ghost" size="icon" onClick={() => openEditModal(connection)}>
                          <Edit className="h-4 w-4" />
                        </Button>
                        <Button variant="ghost" size="icon" onClick={() => openDeleteDialog(connection)}>
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>
                    </TableCell> */}
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={6} className="h-24 text-center">
                    No connections found.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>

        <AddEditConnectionModal
          open={isAddModalOpen}
          onOpenChange={setIsAddModalOpen}
          onSave={handleAddConnection}
          connection={null}
          mode="add"
        />

        <AddEditConnectionModal
          open={isEditModalOpen}
          onOpenChange={setIsEditModalOpen}
          onSave={handleEditConnection}
          connection={currentConnection}
          mode="edit"
        />

        <DeleteConnectionDialog
          open={isDeleteDialogOpen}
          onOpenChange={setIsDeleteDialogOpen}
          onConfirm={() => currentConnection && handleDeleteConnection(currentConnection)}
          connection={currentConnection}
        />
      </CardContent>
    </Card>
  );
};

export default LLMConnectionsTable;
