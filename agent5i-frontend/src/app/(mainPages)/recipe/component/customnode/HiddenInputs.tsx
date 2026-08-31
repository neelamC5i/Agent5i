import { PlusIcon } from "@radix-ui/react-icons";
import { useState } from "react";

interface HiddenInputsProps {
  hiddenInputs: any[];
  onUnhideInput: (index: number) => void;
}

const HiddenInputs = ({ hiddenInputs, onUnhideInput }: HiddenInputsProps) => {
  const [isHiddenInputVisible, setIsHiddenInputVisible] = useState(false);

  if (hiddenInputs.length === 0) return null;

  return (
    <div>
      <div className="flex w-full justify-center p-2">
        <PlusIcon
          width="30"
          height="30"
          className="cursor-pointer"
          onClick={() => setIsHiddenInputVisible(!isHiddenInputVisible)}
        />
      </div>
      {isHiddenInputVisible && (
        <ul className="absolute mt-1 w-72 shadow-lg max-h-60 overflow-auto rounded-lg z-10 bg-popover">
          {hiddenInputs.map((inputHidden: any, index: number) => (
            <li
              key={index}
              className="flex items-center p-4 hover:bg-blue-100 dark:hover:bg-blue-600 cursor-pointer"
              onClick={() => onUnhideInput(index)}
            >
              <span className="text-1lg font-semibold">{inputHidden.title}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

export default HiddenInputs;
