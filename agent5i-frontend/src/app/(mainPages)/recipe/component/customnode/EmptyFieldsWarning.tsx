import { ExclamationTriangleIcon } from "@radix-ui/react-icons";
import { HoverCard, HoverCardContent, HoverCardTrigger } from "@/components/ui/hover-card";

interface EmptyFieldsWarningProps {
  emptyInputCount: number;
  emptyFieldTitles: string[];
}

const EmptyFieldsWarning = ({ emptyInputCount, emptyFieldTitles }: EmptyFieldsWarningProps) => {
  if (emptyInputCount === 0) return null;

  return (
    <HoverCard>
      <HoverCardTrigger asChild>
        <span className="absolute top-0 right-0 transform translate-x-1/2 -translate-y-1/2 bg-red-500 text-white text-xs font-semibold rounded-full w-7 h-7 flex items-center justify-center">
          <span className="text-lg">{emptyInputCount}</span>
        </span>
      </HoverCardTrigger>
      <HoverCardContent side="right" className="w-88 border-2">
        {emptyFieldTitles.map((title, index) => (
          <div className="flex items-center gap-2 p-2 border-b-2" key={index}>
            <ExclamationTriangleIcon color="red" width="24" height="24" />
            <span className="text=lg text-primary"> {title} must not be empty</span>
          </div>
        ))}
      </HoverCardContent>
    </HoverCard>
  );
};

export default EmptyFieldsWarning;
