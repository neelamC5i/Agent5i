"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Upload,
  RefreshCw,
  Trash2,
  Search,
  FileText,
  AlertCircle,
  CheckCircle2,
  Loader2,
  BookOpen,
} from "lucide-react";
import { MagnifyingGlassIcon, Cross2Icon } from "@radix-ui/react-icons";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ScrollArea } from "@/components/ui/scroll-area";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Checkbox } from "@/components/ui/checkbox";
import { useToast } from "@/hooks/use-toast";
import TableSkeletonLoader from "@/components/StaticComponent/tableLoader";
import {
  listKBDocuments,
  uploadKBDocument,
  deleteKBDocument,
  searchKB,
  searchKBDocuments,
  type KBDocument,
  type SearchResultItem,
} from "@/app/services/knowledgeBase";

function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString();
}

function statusBadge(status: string) {
  switch (status) {
    case "indexed":
      return (
        <Badge className="bg-green-500 hover:bg-green-600 gap-1">
          <CheckCircle2 className="w-3 h-3" /> Indexed
        </Badge>
      );
    case "processing":
      return (
        <Badge className="bg-amber-500 hover:bg-amber-600 gap-1">
          <Loader2 className="w-3 h-3 animate-spin" /> Processing
        </Badge>
      );
    case "failed":
      return (
        <Badge className="bg-red-500 hover:bg-red-600 gap-1">
          <AlertCircle className="w-3 h-3" /> Failed
        </Badge>
      );
    default:
      return <Badge>{status}</Badge>;
  }
}

export default function KnowledgeBasePage() {
  const { toast } = useToast();
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);

  // ─── Documents state ────────────────────────────
  const [documents, setDocuments] = useState<KBDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<KBDocument | null>(null);
  const [deleting, setDeleting] = useState(false);

  // ─── Search state ──────────────────────────────
  const [searchQuery, setSearchQuery] = useState("");
  const [searchTopK, setSearchTopK] = useState(5);
  const [searchScope, setSearchScope] = useState<"all" | "selected">("all");
  const [selectedDocIds, setSelectedDocIds] = useState<number[]>([]);
  const [searchResults, setSearchResults] = useState<SearchResultItem[]>([]);
  const [searching, setSearching] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);

  // ─── Load documents ────────────────────────────
  const loadDocuments = useCallback(async () => {
    setLoading(true);
    try {
      const docs = await listKBDocuments();
      setDocuments(docs);
    } catch (err: any) {
      if (err?.message?.includes("401")) {
        router.push("/");
        return;
      }
      toast({
        title: "Error",
        description: "Failed to load documents.",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  }, [router, toast]);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  // ─── Upload handler ────────────────────────────
  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      await uploadKBDocument(file);
      toast({
        title: "Uploaded",
        description: `${file.name} uploaded and indexing started.`,
        variant: "success",
        duration: 3000,
      });
      await loadDocuments();
    } catch (err: any) {
      toast({
        title: "Upload Failed",
        description: err.message || "Something went wrong.",
        variant: "destructive",
      });
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  // ─── Delete handler ────────────────────────────
  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteKBDocument(deleteTarget.id);
      toast({
        title: "Deleted",
        description: `${deleteTarget.filename} removed.`,
        variant: "success",
        duration: 3000,
      });
      setDeleteTarget(null);
      await loadDocuments();
    } catch (err: any) {
      toast({
        title: "Delete Failed",
        description: err.message || "Something went wrong.",
        variant: "destructive",
      });
    } finally {
      setDeleting(false);
    }
  };

  // ─── Search handler ────────────────────────────
  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    setSearching(true);
    setHasSearched(true);
    try {
      let res;
      if (searchScope === "selected" && selectedDocIds.length > 0) {
        res = await searchKBDocuments(selectedDocIds, searchQuery, searchTopK);
      } else {
        res = await searchKB(searchQuery, searchTopK);
      }
      setSearchResults(res.results);
    } catch (err: any) {
      toast({
        title: "Search Failed",
        description: err.message || "Something went wrong.",
        variant: "destructive",
      });
      setSearchResults([]);
    } finally {
      setSearching(false);
    }
  };

  const toggleDocSelection = (docId: number) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId)
        ? prev.filter((id) => id !== docId)
        : [...prev, docId]
    );
  };

  return (
    <div className="bg-card rounded-sm p-4" style={{ height: "calc(80vh - 100px)" }}>
      <div className="flex items-center gap-2 mb-4">
        <BookOpen className="w-5 h-5 text-primary" />
        <h1 className="text-xl font-bold text-primary">Knowledge Base</h1>
      </div>

      <Tabs defaultValue="documents" className="w-full">
        <TabsList className="mb-4">
          <TabsTrigger value="documents">Documents</TabsTrigger>
          <TabsTrigger value="search">Search</TabsTrigger>
        </TabsList>

        {/* ═══ Documents Tab ═══ */}
        <TabsContent value="documents">
          <div className="flex items-center justify-between mb-4">
            <p className="text-sm text-muted-foreground">
              Upload documents to your knowledge base. They will be chunked and indexed automatically.
            </p>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={loadDocuments}
                disabled={loading}
              >
                <RefreshCw className={`w-4 h-4 mr-1 ${loading ? "animate-spin" : ""}`} />
                Refresh
              </Button>
              <Button
                size="sm"
                className="bg-primary hover:text-secondarybackground"
                disabled={uploading}
                onClick={() => fileInputRef.current?.click()}
              >
                {uploading ? (
                  <Loader2 className="w-4 h-4 mr-1 animate-spin" />
                ) : (
                  <Upload className="w-4 h-4 mr-1" />
                )}
                {uploading ? "Uploading..." : "Upload"}
              </Button>
              <input
                ref={fileInputRef}
                type="file"
                className="hidden"
                onChange={handleUpload}
              />
            </div>
          </div>

          {loading ? (
            <TableSkeletonLoader />
          ) : documents.length === 0 ? (
            <Card className="border-dashed">
              <CardContent className="flex flex-col items-center justify-center py-12">
                <FileText className="w-12 h-12 text-muted-foreground mb-3" />
                <h3 className="text-lg font-semibold text-muted-foreground">
                  No documents yet
                </h3>
                <p className="text-sm text-muted-foreground mt-1">
                  Upload a document to get started with your knowledge base.
                </p>
              </CardContent>
            </Card>
          ) : (
            <ScrollArea style={{ height: "calc(80vh - 320px)" }}>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Filename</TableHead>
                    <TableHead className="w-[100px] text-center">Chunks</TableHead>
                    <TableHead className="w-[120px]">Status</TableHead>
                    <TableHead className="w-[180px]">Indexed At</TableHead>
                    <TableHead className="w-[180px]">Uploaded</TableHead>
                    <TableHead className="w-[60px]" />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {documents.map((doc) => (
                    <TableRow key={doc.id}>
                      <TableCell className="font-medium">
                        <div className="flex items-center gap-2">
                          <FileText className="w-4 h-4 text-muted-foreground shrink-0" />
                          <span className="truncate max-w-[300px]">{doc.filename}</span>
                        </div>
                        {doc.error_message && (
                          <p className="text-xs text-red-500 mt-0.5 truncate max-w-[300px]">
                            {doc.error_message}
                          </p>
                        )}
                      </TableCell>
                      <TableCell className="text-center">{doc.chunk_count}</TableCell>
                      <TableCell>{statusBadge(doc.status)}</TableCell>
                      <TableCell className="text-sm text-muted-foreground">
                        {formatDate(doc.indexed_at)}
                      </TableCell>
                      <TableCell className="text-sm text-muted-foreground">
                        {formatDate(doc.created_at)}
                      </TableCell>
                      <TableCell>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="text-red-500 hover:text-red-600 hover:bg-red-50"
                          onClick={() => setDeleteTarget(doc)}
                        >
                          <Trash2 className="w-4 h-4" />
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </ScrollArea>
          )}
        </TabsContent>

        {/* ═══ Search Tab ═══ */}
        <TabsContent value="search">
          <div className="space-y-4">
            {/* Search controls */}
            <div className="flex items-end gap-3 flex-wrap">
              <div className="flex-1 min-w-[260px]">
                <label className="text-sm font-medium mb-1 block">Query</label>
                <div className="flex items-center border rounded-md relative">
                  <Input
                    placeholder="Ask a question about your documents..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                    className="border-0 focus-visible:ring-0"
                  />
                  {searchQuery && (
                    <Cross2Icon
                      className="absolute right-12 w-4 h-4 cursor-pointer text-muted-foreground"
                      onClick={() => {
                        setSearchQuery("");
                        setSearchResults([]);
                        setHasSearched(false);
                      }}
                    />
                  )}
                  <Button
                    size="sm"
                    className="absolute right-0 rounded-none rounded-r h-full px-3 bg-primary hover:text-secondarybackground"
                    onClick={handleSearch}
                    disabled={searching || !searchQuery.trim()}
                  >
                    {searching ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <MagnifyingGlassIcon className="w-4 h-4" />
                    )}
                  </Button>
                </div>
              </div>
              <div className="w-[100px]">
                <label className="text-sm font-medium mb-1 block">Top K</label>
                <Input
                  type="number"
                  min={1}
                  max={50}
                  value={searchTopK}
                  onChange={(e) => setSearchTopK(Number(e.target.value) || 5)}
                  className="h-10"
                />
              </div>
              <div className="w-[180px]">
                <label className="text-sm font-medium mb-1 block">Scope</label>
                <Select
                  value={searchScope}
                  onValueChange={(v) => setSearchScope(v as "all" | "selected")}
                >
                  <SelectTrigger className="h-10">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">All Documents</SelectItem>
                    <SelectItem value="selected">Selected Documents</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            {/* Document selection (when scope = selected) */}
            {searchScope === "selected" && (
              <div className="border rounded-md p-3">
                <p className="text-sm font-medium mb-2">
                  Select documents to search ({selectedDocIds.length} selected)
                </p>
                {documents.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    No documents uploaded yet. Upload documents first.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2 max-h-[150px] overflow-y-auto">
                    {documents
                      .filter((d) => d.status === "indexed")
                      .map((doc) => (
                        <label
                          key={doc.id}
                          className="flex items-center gap-2 p-2 rounded hover:bg-muted cursor-pointer text-sm"
                        >
                          <Checkbox
                            checked={selectedDocIds.includes(doc.id)}
                            onCheckedChange={() => toggleDocSelection(doc.id)}
                          />
                          <FileText className="w-3.5 h-3.5 text-muted-foreground shrink-0" />
                          <span className="truncate">{doc.filename}</span>
                        </label>
                      ))}
                  </div>
                )}
              </div>
            )}

            {/* Search results */}
            {searching && (
              <div className="flex items-center justify-center py-10">
                <Loader2 className="w-6 h-6 animate-spin text-primary mr-2" />
                <span className="text-muted-foreground">Searching...</span>
              </div>
            )}

            {!searching && hasSearched && searchResults.length === 0 && (
              <Card className="border-dashed">
                <CardContent className="flex flex-col items-center justify-center py-10">
                  <Search className="w-10 h-10 text-muted-foreground mb-2" />
                  <p className="text-muted-foreground">No results found for your query.</p>
                </CardContent>
              </Card>
            )}

            {!searching && searchResults.length > 0 && (
              <ScrollArea style={{ height: "calc(80vh - 420px)" }}>
                <div className="space-y-3">
                  {searchResults.map((result) => (
                    <Card key={result.id} className="overflow-hidden">
                      <CardContent className="p-4">
                        <div className="flex items-start justify-between gap-4 mb-2">
                          <div className="flex items-center gap-2 text-sm">
                            <FileText className="w-4 h-4 text-primary shrink-0" />
                            <span className="font-medium">{result.source}</span>
                            <Badge variant="outline" className="text-xs">
                              Chunk {result.chunk_index}
                            </Badge>
                          </div>
                          <div className="flex items-center gap-2 text-xs text-muted-foreground shrink-0">
                            <span>Score: {result.score.toFixed(2)}</span>
                            {result.reranker_score != null && (
                              <span>Rerank: {result.reranker_score.toFixed(2)}</span>
                            )}
                          </div>
                        </div>
                        <p className="text-sm whitespace-pre-wrap leading-relaxed text-foreground/90">
                          {result.content}
                        </p>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </ScrollArea>
            )}
          </div>
        </TabsContent>
      </Tabs>

      {/* ═══ Delete Confirmation Dialog ═══ */}
      <AlertDialog
        open={!!deleteTarget}
        onOpenChange={(open) => !open && setDeleteTarget(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete Document</AlertDialogTitle>
            <AlertDialogDescription>
              Are you sure you want to delete{" "}
              <span className="font-semibold">{deleteTarget?.filename}</span>?
              This will remove the document and all its indexed chunks. This action cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleting}>Cancel</AlertDialogCancel>
            <Button
              variant="destructive"
              onClick={handleDelete}
              disabled={deleting}
            >
              {deleting ? (
                <Loader2 className="w-4 h-4 mr-1 animate-spin" />
              ) : (
                <Trash2 className="w-4 h-4 mr-1" />
              )}
              Delete
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
