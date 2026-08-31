import { Badge } from "@/components/ui/badge";

export const renderCompactParams = (params: any[]) => {
  if (!params || params.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-4 bg-muted/20 rounded-lg">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          width="24"
          height="24"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="text-muted-foreground mb-1"
        >
          <circle cx="12" cy="12" r="10" />
          <line x1="12" y1="8" x2="12" y2="12" />
          <line x1="12" y1="16" x2="12.01" y2="16" />
        </svg>
        <p className="text-muted-foreground italic text-sm">No input parameters defined</p>
      </div>
    );
  }

  // Get field type icon
  const getFieldTypeIcon = (type: string) => {
    switch (type) {
      case "text":
        return (
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="12"
            height="12"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="text-blue-600 dark:text-blue-400"
          >
            <path d="M12 20h9"></path>
            <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"></path>
          </svg>
        );
      case "dropdown":
        return (
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="12"
            height="12"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="text-purple-600 dark:text-purple-400"
          >
            <path d="m6 9 6 6 6-6"></path>
          </svg>
        );
      case "slider":
        return (
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="12"
            height="12"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="text-green-600 dark:text-green-400"
          >
            <line x1="4" x2="20" y1="12" y2="12"></line>
            <circle cx="12" cy="12" r="2"></circle>
          </svg>
        );
      default:
        return (
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="12"
            height="12"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="text-gray-600 dark:text-gray-400"
          >
            <rect width="18" height="18" x="3" y="3" rx="2" ry="2"></rect>
            <line x1="9" x2="15" y1="9" y2="9"></line>
            <line x1="9" x2="15" y1="15" y2="15"></line>
          </svg>
        );
    }
  };

  return (
    <div className="space-y-2">
      {params.map((param, index) => (
        <div key={index} className="bg-white dark:bg-gray-800 border rounded-md overflow-hidden">
          <div className="flex items-center justify-between p-2.5 gap-2">
            <div className="flex items-center gap-2 flex-1 min-w-0">
              <div className="bg-muted/40 p-1 rounded">{getFieldTypeIcon(param.field_type)}</div>
              <div className="font-medium truncate">{param.title || param.name}</div>
            </div>
            <Badge variant="outline" className="text-xs px-1.5 shrink-0">
              {param.field_type}
            </Badge>
          </div>

          {param.values && param.values.length > 0 && (
            <div className="border-t px-2.5 py-1.5 bg-muted/10">
              <div className="flex flex-wrap gap-1">
                {param.values.map((value: string, i: number) => (
                  <Badge
                    key={i}
                    variant="outline"
                    className="bg-blue-50/50 text-xs border-blue-100 px-1.5 py-0 h-5 dark:bg-blue-900/20 dark:border-blue-800/30"
                  >
                    {value}
                  </Badge>
                ))}
              </div>
            </div>
          )}

          {(param.min !== undefined || param.max !== undefined) && (
            <div className="border-t px-2.5 py-1.5 text-xs bg-muted/10">
              <span className="text-muted-foreground">Range:</span>{" "}
              <span className="font-mono">
                {param.min} - {param.max}
              </span>
            </div>
          )}
        </div>
      ))}
    </div>
  );
};
