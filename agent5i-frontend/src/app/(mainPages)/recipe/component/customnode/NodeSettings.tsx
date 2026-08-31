import { Switch } from "@/components/ui/switch";

interface NodeSettingsProps {
  interrupt: boolean;
  evaluatorSwitch: boolean;
  hasEvaluator: boolean;
  onInterruptChange: () => void;
  onEvaluatorChange: () => void;
  disabled?: boolean;
}

const NodeSettings = ({
  interrupt,
  evaluatorSwitch,
  hasEvaluator,
  onInterruptChange,
  onEvaluatorChange,
  disabled = false

}: NodeSettingsProps) => {
  return (
    <>
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-sm">Note: </span>
          <span className="text-sm text-yellow-600"> Please use # symbol to pick previous step output</span>
        </div>
        <div className="flex items-center justify-end gap-4">
          <div className="flex gap-2">
            <p>Interrupt</p>
            <Switch checked={interrupt} onCheckedChange={onInterruptChange} disabled={disabled} />
          </div>
          {hasEvaluator && (
            <div className="flex gap-2">
              <p>Evaluator Switch</p>
              <Switch checked={evaluatorSwitch} onCheckedChange={onEvaluatorChange} disabled={disabled} />
            </div>
          )}
        </div>

      </div>
    </>
  );
};

export default NodeSettings;
