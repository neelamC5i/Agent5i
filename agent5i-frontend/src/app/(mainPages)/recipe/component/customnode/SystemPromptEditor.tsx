import { Textarea } from "@/components/ui/textarea";

interface SystemPromptEditorProps {
  systemPrompt: string;
  onSystemPromptChange: (e: React.ChangeEvent<HTMLTextAreaElement>) => void;
  isDisabled?: boolean;
}

const SystemPromptEditor = ({ systemPrompt, onSystemPromptChange, isDisabled = false }: SystemPromptEditorProps) => {
  return (
    <div className="p-2">
      <label className="font-semibold text-sm text-popover-foreground">System Prompt:</label>
      <Textarea
        value={systemPrompt}
        onChange={onSystemPromptChange}
        style={{ width: "100%" }}
        className="text-sm rounded h-[100px]"
        disabled={isDisabled}
      />
    </div>
  );
};

export default SystemPromptEditor;
