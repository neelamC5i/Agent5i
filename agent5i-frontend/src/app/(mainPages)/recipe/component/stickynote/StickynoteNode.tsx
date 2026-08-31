import { NodeResizer } from '@xyflow/react'
import React, { useState, useEffect, useMemo } from 'react'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Trash2, MoreVertical } from 'lucide-react'

const StickynoteNode = ({ node, data, isHistory, onDelete }: any) => {
  const [title, setTitle] = useState(data.title || '')
  const [description, setDescription] = useState(data.label || '')
  const [bgColor, setBgColor] = useState(data.bgColor || '#0ea5e9')

  const disabled = isHistory;

  // Calculate text color based on background
  const textColor = useMemo(() => {
    const hex = bgColor.replace('#', '')
    const r = parseInt(hex.substring(0, 2), 16)
    const g = parseInt(hex.substring(2, 4), 16)
    const b = parseInt(hex.substring(4, 6), 16)
    const brightness = Math.sqrt(0.299 * (r * r) + 0.587 * (g * g) + 0.114 * (b * b))
    return brightness < 150 ? '#fff' : '#000'
  }, [bgColor])

  // Update the node data when inputs change
  const updateNodeData = (newData: any) => {
    if (node && node.data) {
      Object.assign(node.data, newData);
    }
  }

  const handleTitleChange = (e: any) => {
    e.stopPropagation();
    const newTitle = e.target.value;
    setTitle(newTitle);
    updateNodeData({ title: newTitle });
  }

  const handleDescriptionChange = (e: any) => {
    e.stopPropagation();
    const newDescription = e.target.value;
    setDescription(newDescription);
    updateNodeData({ label: newDescription });
  }

  const handleColorChange = (e: any) => {
    e.stopPropagation();
    const newColor = e.target.value;
    setBgColor(newColor);
    updateNodeData({ bgColor: newColor });
  }

  const handleDeleteNote = () => {
    onDelete(node.id);
  }

  // Update local state if data changes externally
  useEffect(() => {
    setTitle(data.title || '');
    setDescription(data.label || '');
    setBgColor(data.bgColor || '#0ea5e9');
  }, [data]);

  return (
    <div className='h-full relative'>
      <NodeResizer
        isVisible={node?.selected}
        minWidth={250}
        minHeight={100}
        handleStyle={{
          width: 10,
          height: 10,
        }}
        lineStyle={{
          strokeWidth: 2,
        }}
      />

      {/* Invisible overlay to make node selection easier */}
      <div
        className="absolute inset-0 "
        style={{
          zIndex: node?.selected ? -1 : 1,
          pointerEvents: node?.selected ? 'none' : 'auto'
        }}
      />

      {/* <Handle type="target" position={Position.Left} style={{ visibility: 'hidden'}} /> */}

      <div className="p-2 flex flex-col w-full h-full rounded" style={{ backgroundColor: bgColor }}>
        <div
          className='rounded-t-md font-semibold text-sm flex items-center justify-between'
          style={{ color: textColor }}
        >
          <input
            className={`p-1 w-full bg-transparent border-none outline-none rounded text-xl focus:ring-1 focus:ring-gray-300 placeholder-opacity-50 ${textColor === '#fff' ? 'placeholder-[#fff]' : 'placeholder-[#000]'}`}
            value={title}
            onChange={handleTitleChange}
            onClick={(e) => e.stopPropagation()}
            onMouseDown={(e) => e.stopPropagation()}
            placeholder="Add title..."
            disabled={disabled}
          />
          {!disabled && (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button className="focus:outline-none" onClick={(e) => e.stopPropagation()}>
                  <MoreVertical size={24} color={textColor} />
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-36">
                <DropdownMenuItem 
                  className="flex items-center cursor-pointer p-0"
                  onSelect={(e) => {
                    // Prevent the default behavior which closes the dropdown
                    e.preventDefault();
                  }}
                >
                  <label className="flex items-center w-full p-2 cursor-pointer">
                    <input
                      type="color"
                      value={bgColor}
                      onChange={(e) => {
                        handleColorChange(e);
                        // Keep dropdown open after color selection
                        e.stopPropagation();
                      }}
                      className="p-0 w-6 h-6 cursor-pointer"
                      onClick={(e) => {
                        e.stopPropagation();
                      }}
                    />
                    <span className="ml-2 text-xs">Change Color</span>
                  </label>
                </DropdownMenuItem>

                <DropdownMenuItem
                  className="flex items-center gap-2 cursor-pointer"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDeleteNote();
                  }}
                >
                  <Trash2 size={14} />
                  <span>Delete</span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </div>

        <div className='text-sm flex-grow rounded-b-md' style={{ color: textColor }}>
          <textarea
            className={`p-1 w-full h-full  bg-transparent border-none outline-none resize-none focus:ring-1 focus:ring-gray-300 rounded placeholder-opacity-50 ${textColor === '#fff' ? 'placeholder-[#fff]' : 'placeholder-[#000]'}`}
            value={description}
            onChange={handleDescriptionChange}
            onClick={(e) => e.stopPropagation()}
            onMouseDown={(e) => e.stopPropagation()}
            placeholder="Add description..."
            disabled={disabled}
          />
        </div>
      </div>

      {/* <Handle type="source" position={Position.Right} style={{ visibility: 'hidden' }} /> */}
    </div>
  )
}

export default StickynoteNode