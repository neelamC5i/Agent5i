export const serverUrl  = "https://philips-signify.c5ailabs.com:8002"

export async function uploadDWGFile(file: File) {
  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await fetch(`${serverUrl}/upload-dwg/`, {
      method: "POST",
      headers: {
        "Accept": "application/json",
      },
      body: formData,
    });
    if (!response.ok) {
      throw new Error("Failed to upload file");
    }

    return await response.json();
  } catch (error) {
    console.error(error);
    throw error;
  }

  // return sampleupload;
}

export async function exportDWGFile(file: File, selectedLayers: string[]) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("layer_request", JSON.stringify({ layers_to_freeze: selectedLayers }));

  try {
    const response = await fetch(`${serverUrl}/export/`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      throw new Error("Failed to export file");
    }

    return await response.json();
  } catch (error) {
    console.error(error);
    throw error;
  }

}
