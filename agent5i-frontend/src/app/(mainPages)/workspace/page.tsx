"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  FolderOpen,
  RefreshCw,
  Download,
  Trash2,
  AlertCircle,
  ChevronRight,
  Folder,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { useToast } from "@/hooks/use-toast";
import {
  listUserWorkspace,
  downloadUserWorkspaceFile,
  deleteUserWorkspaceFile,
  UserWorkspaceApiError,
  type WorkspaceFileItem,
  type WorkspaceDirectoryItem,
} from "@/app/services/userWorkspace";

function formatFileSize(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
}

function formatDate(iso: string | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString();
}

export default function WorkspacePage() {
  const router = useRouter();
  const { toast } = useToast();

  const [browsePath, setBrowsePath] = useState("");
  const [workspaceRoot, setWorkspaceRoot] = useState<string | null>(null);
  const [workspaceUserId, setWorkspaceUserId] = useState<number | null>(null);
  const [files, setFiles] = useState<WorkspaceFileItem[]>([]);
  const [directories, setDirectories] = useState<WorkspaceDirectoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  const [deleteTarget, setDeleteTarget] = useState<WorkspaceFileItem | null>(null);
  const [deletingPath, setDeletingPath] = useState<string | null>(null);
  const [downloadingPath, setDownloadingPath] = useState<string | null>(null);
  const loadRequestId = useRef(0);

  const handleAuthError = useCallback(
    (status: number) => {
      if (status === 401) {
        toast({
          title: "Sign in required",
          description: "Your session has expired. Please sign in again.",
          variant: "destructive",
        });
        router.push("/");
      }
    },
    [router, toast]
  );

  const loadWorkspace = useCallback(
    async (path: string) => {
      const requestId = ++loadRequestId.current;
      setListError(null);
      setLoading(true);
      try {
        const data = await listUserWorkspace(path);
        if (requestId !== loadRequestId.current) {
          return;
        }
        setBrowsePath(data.path);
        setWorkspaceRoot(data.root ?? null);
        setWorkspaceUserId(typeof data.user_id === "number" ? data.user_id : null);
        setFiles(data.files);
        setDirectories(data.directories);
      } catch (e) {
        if (requestId !== loadRequestId.current) {
          return;
        }
        const message =
          e instanceof UserWorkspaceApiError
            ? e.message
            : "We could not load your workspace files. Please try again.";
        setListError(message);
        if (e instanceof UserWorkspaceApiError) {
          handleAuthError(e.status);
        }
        toast({
          title: "Could not load files",
          description: message,
          variant: "destructive",
        });
      } finally {
        if (requestId === loadRequestId.current) {
          setLoading(false);
        }
      }
    },
    [handleAuthError, toast]
  );

  useEffect(() => {
    void loadWorkspace(browsePath);
  }, [browsePath, loadWorkspace]);

  const pathSegments = browsePath ? browsePath.split("/").filter(Boolean) : [];

  const navigateToPath = (path: string) => {
    setBrowsePath(path);
  };

  const onDownload = async (item: WorkspaceFileItem) => {
    setDownloadingPath(item.relative_path);
    try {
      await downloadUserWorkspaceFile(item.relative_path, item.name);
      toast({ title: "Download started", description: item.name });
    } catch (e) {
      const message =
        e instanceof UserWorkspaceApiError ? e.message : "Download failed. Please try again.";
      if (e instanceof UserWorkspaceApiError) {
        handleAuthError(e.status);
      }
      toast({ title: "Download failed", description: message, variant: "destructive" });
    } finally {
      setDownloadingPath(null);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    const rel = deleteTarget.relative_path;
    setDeletingPath(rel);
    try {
      await deleteUserWorkspaceFile(rel);
      toast({ title: "File deleted", description: deleteTarget.name });
      setDeleteTarget(null);
      await loadWorkspace(browsePath);
    } catch (e) {
      const message =
        e instanceof UserWorkspaceApiError ? e.message : "Could not delete this file.";
      if (e instanceof UserWorkspaceApiError) {
        handleAuthError(e.status);
      }
      toast({ title: "Delete failed", description: message, variant: "destructive" });
    } finally {
      setDeletingPath(null);
    }
  };

  const isEmpty = !loading && !listError && files.length === 0 && directories.length === 0;

  return (
    <div className="container mx-auto p-6 space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:justify-between sm:items-center">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <FolderOpen className="h-8 w-8 text-primary" />
            Workspace
          </h1>
          <p className="text-muted-foreground mt-2">
            Files on the server in your personal folder (Try Me uploads and agent outputs). This is
            separate from Vault (Azure storage).
          </p>
          {workspaceRoot && (
            <p className="text-sm text-muted-foreground mt-1">
              Folder:{" "}
              <span className="font-mono text-foreground">
                {workspaceRoot}
                {browsePath ? `/${browsePath}` : ""}
              </span>
              {!loading && (
                <span>
                  {" "}
                  · {files.length} file{files.length === 1 ? "" : "s"}
                  {workspaceUserId !== null ? ` (user ${workspaceUserId})` : ""}
                </span>
              )}
            </p>
          )}
        </div>
        <Button
          variant="outline"
          onClick={() => void loadWorkspace(browsePath)}
          disabled={loading}
        >
          <RefreshCw className={`h-4 w-4 mr-2 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </Button>
      </div>

      <nav className="flex flex-wrap items-center gap-1 text-sm text-muted-foreground">
        <button
          type="button"
          className="hover:text-foreground font-medium"
          onClick={() => navigateToPath("")}
        >
          static/users/…
        </button>
        {pathSegments.map((segment, idx) => {
          const pathUpTo = pathSegments.slice(0, idx + 1).join("/");
          return (
            <span key={pathUpTo} className="flex items-center gap-1">
              <ChevronRight className="h-4 w-4" />
              <button
                type="button"
                className="hover:text-foreground"
                onClick={() => navigateToPath(pathUpTo)}
              >
                {segment}
              </button>
            </span>
          );
        })}
      </nav>

      {listError && !loading && (
        <Card className="border-destructive/50 bg-destructive/5">
          <CardContent className="flex items-center gap-3 pt-6">
            <AlertCircle className="h-5 w-5 text-destructive shrink-0" />
            <div>
              <p className="font-medium text-destructive">Something went wrong</p>
              <p className="text-sm text-muted-foreground mt-1">{listError}</p>
              <Button
                variant="outline"
                size="sm"
                className="mt-3"
                onClick={() => void loadWorkspace(browsePath)}
              >
                Try again
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {isEmpty && (
        <Card>
          <CardContent className="py-16 text-center text-muted-foreground">
            <FolderOpen className="h-12 w-12 mx-auto mb-4 opacity-40" />
            <p className="text-lg font-medium text-foreground">No files in this folder</p>
            <p className="mt-2 max-w-md mx-auto">
              Upload files in Try Me chat or run agents that write to your workspace folder.
            </p>
          </CardContent>
        </Card>
      )}

      {(loading || directories.length > 0 || files.length > 0) && !listError && (
        <Card>
          <CardContent className="p-0 pt-0">
            {loading ? (
              <div className="p-8 text-center text-muted-foreground">Loading workspace…</div>
            ) : (
              <Table className="table-fixed">
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-[38%] max-w-[22rem] text-left">Name</TableHead>
                    <TableHead className="w-[12%] text-center">Size</TableHead>
                    <TableHead className="w-[22%] text-center">Last updated</TableHead>
                    <TableHead className="w-[28%] text-center">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {directories.map((dir) => (
                    <TableRow key={dir.relative_path}>
                      <TableCell className="max-w-0 text-left">
                        <button
                          type="button"
                          className="inline-flex max-w-full items-center gap-2 truncate font-medium hover:text-primary"
                          title={dir.name}
                          onClick={() => navigateToPath(dir.relative_path)}
                        >
                          <Folder className="h-4 w-4 shrink-0 text-muted-foreground" />
                          <span className="truncate">{dir.name}</span>
                        </button>
                      </TableCell>
                      <TableCell className="text-center">—</TableCell>
                      <TableCell className="text-center">—</TableCell>
                      <TableCell />
                    </TableRow>
                  ))}
                  {files.map((item) => {
                    const rowBusy =
                      deletingPath === item.relative_path ||
                      downloadingPath === item.relative_path;
                    return (
                      <TableRow key={item.relative_path}>
                        <TableCell className="max-w-0 truncate text-left font-medium" title={item.name}>
                          {item.name}
                        </TableCell>
                        <TableCell className="text-center">{formatFileSize(item.size)}</TableCell>
                        <TableCell className="text-center text-muted-foreground">
                          {formatDate(item.last_modified)}
                        </TableCell>
                        <TableCell className="text-center">
                          <div className="flex items-center justify-center gap-2">
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => void onDownload(item)}
                              disabled={rowBusy}
                            >
                              <Download className="h-4 w-4 mr-1" />
                              {downloadingPath === item.relative_path ? "…" : "Download"}
                            </Button>
                            <Button
                              variant="destructive"
                              size="sm"
                              onClick={() => setDeleteTarget(item)}
                              disabled={rowBusy}
                            >
                              <Trash2 className="h-4 w-4 mr-1" />
                              {deletingPath === item.relative_path ? "…" : "Delete"}
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      )}

      <AlertDialog open={!!deleteTarget} onOpenChange={(open) => !open && setDeleteTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this file?</AlertDialogTitle>
            <AlertDialogDescription>
              This removes{" "}
              <span className="font-medium text-foreground">{deleteTarget?.name}</span> from your
              workspace on the server. You cannot undo this action.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deletingPath !== null}>Cancel</AlertDialogCancel>
            <Button
              variant="destructive"
              disabled={deletingPath !== null}
              onClick={() => void confirmDelete()}
            >
              {deletingPath ? "Deleting…" : "Delete"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
