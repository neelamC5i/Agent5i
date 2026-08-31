"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Vault, RefreshCw, Upload, ExternalLink, Trash2, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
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
  listUserFiles,
  uploadUserFile,
  deleteUserFile,
  deleteBlobNameFromItem,
  invalidateUserFilesListCache,
  UserFilesApiError,
  type UserFileListItem,
} from "@/app/services/userFiles";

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

export default function VaultPage() {
  const router = useRouter();
  const { toast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [files, setFiles] = useState<UserFileListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [uploading, setUploading] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<UserFileListItem | null>(null);
  const [deletingBlobName, setDeletingBlobName] = useState<string | null>(null);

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

  const loadFiles = useCallback(async () => {
    invalidateUserFilesListCache();
    setListError(null);
    setLoading(true);
    try {
      const list = await listUserFiles();
      setFiles(list);
    } catch (e) {
      const message =
        e instanceof UserFilesApiError ? e.message : "We could not load your files. Please try again.";
      setListError(message);
      if (e instanceof UserFilesApiError) {
        handleAuthError(e.status);
      }
      toast({
        title: "Could not load files",
        description: message,
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  }, [handleAuthError, toast]);

  useEffect(() => {
    loadFiles();
  }, [loadFiles]);

  const onPickFile = () => fileInputRef.current?.click();

  const onFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setUploading(true);
    setUploadProgress(0);
    try {
      await uploadUserFile(file, ({ loaded, total }) => {
        if (total > 0) {
          setUploadProgress(Math.round((loaded / total) * 100));
        }
      });
      setUploadProgress(100);
      toast({ title: "Upload complete", description: `${file.name} was uploaded.` });
      await loadFiles();
    } catch (err) {
      const message =
        err instanceof UserFilesApiError
          ? err.message
          : "Something went wrong while uploading. Please try again.";
      toast({
        title: "Upload failed",
        description: message,
        variant: "destructive",
      });
      if (err instanceof UserFilesApiError) {
        handleAuthError(err.status);
      }
    } finally {
      setUploading(false);
      setUploadProgress(null);
    }
  };

  const openOrRefreshUrl = async (item: UserFileListItem) => {
    let url = item.download_url;
    if (!url) {
      try {
        invalidateUserFilesListCache();
        const fresh = await listUserFiles();
        setFiles(fresh);
        const match = fresh.find(
          (f) => deleteBlobNameFromItem(f) === deleteBlobNameFromItem(item) || f.name === item.name
        );
        url = match?.download_url;
      } catch (err) {
        const message =
          err instanceof UserFilesApiError
            ? err.message
            : "We could not refresh the download link. Try again.";
        toast({ title: "Could not open file", description: message, variant: "destructive" });
        if (err instanceof UserFilesApiError) {
          handleAuthError(err.status);
        }
        return;
      }
    }
    if (url) {
      window.open(url, "_blank", "noopener,noreferrer");
    } else {
      toast({
        title: "Link not ready",
        description: "We could not get a download link. Use Refresh and try again.",
        variant: "destructive",
      });
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    const blobName = deleteBlobNameFromItem(deleteTarget);
    setDeletingBlobName(blobName);
    try {
      await deleteUserFile(blobName);
      toast({ title: "File removed", description: `${deleteTarget.name} was deleted.` });
      setDeleteTarget(null);
      await loadFiles();
    } catch (err) {
      const message =
        err instanceof UserFilesApiError
          ? err.message
          : "We could not delete that file. Please try again.";
      toast({
        title: "Delete failed",
        description: message,
        variant: "destructive",
      });
      if (err instanceof UserFilesApiError) {
        handleAuthError(err.status);
      }
      await loadFiles();
    } finally {
      setDeletingBlobName(null);
    }
  };

  const isDeletingRow = (item: UserFileListItem) =>
    deletingBlobName !== null && deletingBlobName === deleteBlobNameFromItem(item);

  return (
    <div className="container mx-auto p-6 space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:justify-between sm:items-center">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Vault className="h-8 w-8 text-primary" />
            Vault
          </h1>
          <p className="text-muted-foreground mt-2">
            Upload and manage your files. Download links expire; refresh the list if a link stops working.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <input
            ref={fileInputRef}
            type="file"
            className="hidden"
            onChange={onFileChange}
            disabled={uploading}
          />
          <Button onClick={onPickFile} disabled={uploading}>
            <Upload className="h-4 w-4 mr-2" />
            {uploading ? "Uploading…" : "Upload file"}
          </Button>
          <Button variant="outline" onClick={() => loadFiles()} disabled={loading || uploading}>
            <RefreshCw className={`h-4 w-4 mr-2 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </div>

      {uploadProgress !== null && uploading && (
        <div className="space-y-2 max-w-md">
          <p className="text-sm text-muted-foreground">Uploading… {uploadProgress}%</p>
          <Progress value={uploadProgress} />
        </div>
      )}

      {listError && !loading && (
        <Card className="border-destructive/50 bg-destructive/5">
          <CardContent className="flex items-center gap-3 pt-6">
            <AlertCircle className="h-5 w-5 text-destructive shrink-0" />
            <div>
              <p className="font-medium text-destructive">Something went wrong</p>
              <p className="text-sm text-muted-foreground mt-1">{listError}</p>
              <Button variant="outline" size="sm" className="mt-3" onClick={() => loadFiles()}>
                Try again
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {!loading && !listError && files.length === 0 && (
        <Card>
          <CardContent className="py-16 text-center text-muted-foreground">
            <Vault className="h-12 w-12 mx-auto mb-4 opacity-40" />
            <p className="text-lg font-medium text-foreground">No files yet</p>
            <p className="mt-2 max-w-md mx-auto">
              Upload a file to get started. Only you can see the files listed here.
            </p>
            <Button className="mt-6" onClick={onPickFile} disabled={uploading}>
              <Upload className="h-4 w-4 mr-2" />
              Upload file
            </Button>
          </CardContent>
        </Card>
      )}

      {(loading || (files.length > 0 && !listError)) && (
        <Card>
          <CardContent className="p-0 pt-0">
            {loading ? (
              <div className="p-8 text-center text-muted-foreground">Loading your files…</div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead className="w-[100px]">Size</TableHead>
                    <TableHead className="w-[200px]">Last updated</TableHead>
                    <TableHead className="w-[200px] text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {files.map((item) => {
                    const blob = deleteBlobNameFromItem(item);
                    const rowBusy = isDeletingRow(item);
                    return (
                      <TableRow key={blob}>
                        <TableCell className="font-medium max-w-[280px] truncate" title={item.name}>
                          {item.name}
                        </TableCell>
                        <TableCell>
                          {typeof item.size === "number" ? formatFileSize(item.size) : "—"}
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          {formatDate(item.last_modified)}
                        </TableCell>
                        <TableCell className="text-right space-x-2">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => openOrRefreshUrl(item)}
                            disabled={rowBusy || uploading}
                          >
                            <ExternalLink className="h-4 w-4 mr-1" />
                            Open
                          </Button>
                          <Button
                            variant="destructive"
                            size="sm"
                            onClick={() => setDeleteTarget(item)}
                            disabled={rowBusy || uploading}
                          >
                            <Trash2 className="h-4 w-4 mr-1" />
                            {rowBusy ? "…" : "Delete"}
                          </Button>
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
              <span className="font-medium text-foreground">{deleteTarget?.name}</span> from your Vault.
              You cannot undo this action.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deletingBlobName !== null}>Cancel</AlertDialogCancel>
            <Button
              variant="destructive"
              disabled={deletingBlobName !== null}
              onClick={() => void confirmDelete()}
            >
              {deletingBlobName ? "Deleting…" : "Delete"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
