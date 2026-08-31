import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";

export const renderTools = (tools: string) => {
  if (!tools || tools === "[]") {
    return (
      <div className="flex items-center gap-2 text-muted-foreground italic p-4 bg-muted/20 rounded-lg">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <circle cx="12" cy="12" r="10" />
          <line x1="12" y1="8" x2="12" y2="12" />
          <line x1="12" y1="16" x2="12.01" y2="16" />
        </svg>
        <p>No tools specified</p>
      </div>
    );
  }

  try {
    // Parse the JSON tools
    const parsedTools = JSON.parse(tools);

    return (
      <div className="space-y-3">
        {parsedTools.map((tool: any, index: number) => (
          <Card key={index} className="overflow-hidden border">
            <div className="bg-blue-50/50 dark:bg-blue-900/20 p-3 border-b flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="bg-blue-100 dark:bg-blue-800 p-1.5 rounded-md">
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="text-blue-600 dark:text-blue-300"
                  >
                    <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
                  </svg>
                </div>
                <h4 className="font-medium">{tool.name || "Unnamed Tool"}</h4>
              </div>
              {tool.type && <Badge variant="outline">{tool.type}</Badge>}
            </div>

            <div className="p-3 text-sm">
              {tool.description && <div className="mb-2 text-muted-foreground">{tool.description}</div>}

              {tool.parameters && (
                <div className="mt-2">
                  <div className="text-xs font-medium text-muted-foreground mb-1">Parameters:</div>
                  <div className="bg-muted/20 rounded-md p-2 font-mono text-xs space-y-1">
                    {Object.keys(tool.parameters).map((key, i) => (
                      <div key={i} className="flex items-start">
                        <span className="text-blue-600 dark:text-blue-400 mr-2">{key}:</span>
                        <span className="text-muted-foreground">
                          {typeof tool.parameters[key] === "object"
                            ? JSON.stringify(tool.parameters[key])
                            : tool.parameters[key].toString()}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </Card>
        ))}
      </div>
    );
  } catch (error) {
    // Fallback to displaying as plain text if JSON parsing fails
    return (
      <div className="bg-muted/30 p-4 rounded-lg font-mono text-sm">
        <pre className="whitespace-pre-wrap">{tools}</pre>
      </div>
    );
  }
};
