"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { exportDWGFile, serverUrl, uploadDWGFile } from "@/app/services/Dwg";
import { UploadCloudIcon } from "lucide-react";
import LayerSelection from "./LayerSelection";
import ImageWithModal from "@/components/ImageWithModal";


const steps = [
  { label: "Upload" },
  { label: "Select Layers" },
  { label: "Preview" },
];

export default function DWGStepper() {
  const [step, setStep] = useState<number>(1);
  const [file, setFile] = useState<File | null>(null);
  const [layers, setLayers] = useState<Record<string, string[]>>({});
  const [selectedLayers, setSelectedLayers] = useState<string[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const { toast } = useToast();
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const [suggestedLayers, setSuggestedLayers] = useState<any[]>([]);
  const [exportResponse, setExportResponse] = useState<any>();

  const handleDragOver = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);

    if (event.dataTransfer.files?.length) {
      setFile(event.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    if (event.target.files?.[0]) {
      setFile(event.target.files[0]);
    }
  };

  const handleUpload = async () => {
    if (!file) {
      toast({
        title: "Error",
        description: "Please select a .dwg file to upload",
        variant: "destructive",
        duration: 2000,
      });
      return;
    }
    setLoading(true);

    try {
      const { layers, suggested_layers } = await uploadDWGFile(file);
      setLayers(layers);
      setSuggestedLayers(suggested_layers)
      setStep(2);
      toast({
        title: "Success",
        description: "File Uploaded Successfully.",
        variant: "success",
        duration: 2000,
      });
    } catch (error) {
      toast({
        title: "Error",
        description: "Error Uploading File",
        variant: "destructive",
        duration: 2000,
      });
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async () => {
    if (!file) return;
    setLoading(true);

    try {
      const response = await exportDWGFile(file, selectedLayers);
      toast({
        title: "Export Successful!",
        description: response.message,
        variant: "success",
        duration: 2000,
      });
      // setStep(1);
      // setFile(null);
      // setLayers({});
      // setSelectedLayers([]);
      setExportResponse(response);
      setStep(3);
      // setDwgDialog(false);
    } catch (error) {
      toast({
        title: "Error",
        description: "Export Failed",
        variant: "destructive",
        duration: 2000,
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full mx-auto p-6 h-full">
      {/* Stepper */}

      <div className="flex items-center justify-between mb-6 relative w-full">
        {steps.map((stepData, index) => (
          <>
            <div key={index} className="flex items-center ">
              <div className="relative flex flex-col items-center">
                {/* Step Circle */}
                <div
                  className={`border w-20 h-20 flex items-center justify-center text-center  rounded-full font-semibold ${step >= index + 1 ? "bg-primary text-primary-foreground" : "bg-primary-foreground text-primary"
                    }`}
                >
                  {/* {index + 1} */}
                  {/* <span className={`mt-2 text-sm ${step >= index + 1 ? " font-semibold" : "text-gray-500"}`}> */}
                  {stepData.label}
                  {/* </span> */}
                </div>

                {/* Step Label */}

              </div>
            </div>
            {/* Connecting Line */}
            {index < steps.length - 1 && (
              <div className="flex-grow h-1 bg-primary-foreground w-full">
                <div
                  className="h-1 bg-primary transition-all duration-500"
                  style={{ width: step > index + 1 ? "100%" : "0%" }}
                />
              </div>
            )}

          </>

        ))}
      </div>

      {step === 1 && (
        <div className="w-full flex items-center justify-center">
          <div className="flex w-full h-full flex-col items-center justify-between">
            <h3 className="text-lg font-semibold mb-4">Please upload the Autocad file</h3>
            <div
              className={`p-4 border-2 border-dashed w-full h-full flex flex-col items-center gap-4 ${isDragging ? "bg-primary-foreground" : ""}`}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
            >
              <UploadCloudIcon size={72} />
              <p>{file ? file.name : "Select a file or drag and drop here."}</p>
              <Input className="w-72 hidden" type="file" accept=".dwg" onChange={handleFileChange} />
              <Button variant="outline" onClick={() => {
                const fileInput = document.querySelector("input[type='file']") as HTMLInputElement | null;
                fileInput?.click();
              }}>
                {file ? "Change File" : "Choose File"}
              </Button>
            </div>
            <div className="flex justify-between mt-4">
              <Button className="" onClick={handleUpload} disabled={loading}>
                {loading ? "Uploading..." : "Upload & Next"}
              </Button>
            </div>
          </div>
        </div>
      )}

      {step === 2 &&
        <>
          <LayerSelection layersData={layers} suggestedLayers={suggestedLayers} setSelectedLayersToExport={setSelectedLayers}/>

          {/* Navigation Buttons */}
          <div className="flex justify-between mt-4">
            <Button variant="outline" onClick={() => setStep(1)}>Back</Button>
            <Button onClick={handleExport} disabled={loading}>{loading ? "Processing..." : "Export"}</Button>
          </div>
        </>
      }

      {step === 3 && (
        <div className="p-4">
          {/* <h3 className="text-lg font-semibold mb-4">Confirm Export</h3>
          <p className="text-sm mb-4">Selected Layers will be frozen or removed.</p> */}

          {/* Display images side by side */}
          {exportResponse?.intial_screenshot && exportResponse?.final_screenshot && (
            <div className="flex gap-4 mb-4">
              <div className="flex-1 text-center">
                <h4 className="text-sm font-medium mb-2">Before</h4>
                <ImageWithModal
                  src={`${serverUrl}/download-screenshot/${exportResponse.intial_screenshot}`}
                  alt="Initial Screenshot"
                  className="w-full h-auto border border-gray-300 rounded-md"
                />
                <a
                  href={`${serverUrl}/download-screenshot/${exportResponse.intial_screenshot}`}
                  download="before_screenshot.jpg"
                  className="mt-2 inline-block px-3 py-1.5 text-sm bg-primary text-primary-foreground"
                >
                  Download Image
                </a>
              </div>
              <div className="flex-1 text-center">
                <h4 className="text-sm font-medium mb-2">After</h4>
                <ImageWithModal
                  src={`${serverUrl}/download-screenshot/${exportResponse.final_screenshot}`}
                  alt="Final Screenshot"
                  className="w-full h-auto border border-gray-300 rounded-md"
                />
                <a
                  href={`${serverUrl}/download-screenshot/${exportResponse.final_screenshot}`}
                  download="after_screenshot.jpg"
                  className="m-2  inline-block px-3 py-1.5 text-sm bg-primary text-primary-foreground"
                >
                  Download Image
                </a>

                <a
                  href={`${serverUrl}/download-file/${exportResponse.output_file_path}`}
                  download="after_screenshot.jpg"
                  className="m-2 ml-2 inline-block px-3 py-1.5 text-sm bg-primary text-primary-foreground"
                >
                  Download Dwg File
                </a>
              </div>
            </div>
          )}


          <div className="flex justify-between">
            <Button variant="outline" onClick={() => setStep(2)}>Back</Button>
          </div>
        </div>
      )}

    </div>
  );
}
