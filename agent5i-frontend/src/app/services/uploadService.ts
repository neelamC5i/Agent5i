import { BASE_URL } from "./config";
import { cookieUtils } from "@/lib/cookieUtils";

// Get pre-signed URL for upload (backend sets blob_name; image_url is derived on read)
const getUploadUrl = async (agentId: string, mimetype: string): Promise<{ upload_url: string }> => {
  const response = await fetch(`${BASE_URL}/custom_agents/upload_image`, {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${cookieUtils.get('access-token')}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ 
      agent_id: agentId, 
      mimetype: mimetype 
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to get upload URL: ${response.statusText}`);
  }

  const result = await response.json();
  return result;
};

// Upload blob to Azure Blob Storage
export const uploadToBlob = async (blob: Blob, agentId: string, contentType: string): Promise<void> => {
  try {
    const { upload_url } = await getUploadUrl(agentId, contentType);

    const uploadResponse = await fetch(upload_url, {
      method: 'PUT',
      headers: {
        'x-ms-blob-type': 'BlockBlob',
        'Content-Type': contentType,
      },
      body: blob,
    });

    if (!uploadResponse.ok) {
      throw new Error(`Blob upload failed: ${uploadResponse.statusText}`);
    }
  } catch (error) {
    console.error('Upload to blob error:', error);
    throw error;
  }
};

// Upload a File or Blob to blob storage using the agent ID
export const uploadImageFile = async (file: File | Blob, agentId: string): Promise<void> => {
  const validTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp', 'image/svg+xml'];
  const contentType = file instanceof File ? file.type : (file.type || 'image/png');
  
  if (!validTypes.includes(contentType)) {
    throw new Error('Please select a valid image file (JPEG, PNG, GIF, WebP, or SVG)');
  }
  
  const maxSize = 5 * 1024 * 1024; // 5MB
  if (file.size > maxSize) {
    throw new Error('File size must be less than 5MB');
  }

  await uploadToBlob(file, agentId, contentType);
};