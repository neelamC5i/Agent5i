import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

export const getRecipe = async (enviornment: string) => {
  const response = await fetch(`${BASE_URL}/recipes/?environment=${enviornment}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

/** Full workflow graph (positions, edges, sticky notes) — use for editor/history, not list cards. */
export const getRecipeById = async (
  id: string | number,
  environment: string
): Promise<Record<string, unknown> | null> => {
  const response = await fetch(
    `${BASE_URL}/recipes/?environment=${environment}&id=${id}`,
    {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${cookieUtils.get("access-token")}`,
      },
    }
  );
  if (!response.ok) {
    throw new Error(`Failed to fetch recipe: ${response.status}`);
  }
  const jsonData = await response.json();
  if (Array.isArray(jsonData) && jsonData.length > 0) {
    return jsonData[0];
  }
  return null;
};

export const getFolderRecipe = async (enviornment: string, folder: string) => {
  const response = await fetch(`${BASE_URL}/recipes/?environment=${enviornment}&folder=${folder}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const exicuteRecipe = async (payload: FormData) => {
  const myHeaders = new Headers();
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/recipes/execute`, {
    method: "POST",
    body: payload,
    headers: myHeaders
  });

  return response;
};

export const createRecipe = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/recipes/`, {
    method: "POST",
    body: payload,
    headers: myHeaders
  });

  return response;
};
export const getRecipeHistory = async (reipeId: string) => {
  const response = await fetch(`${BASE_URL}/recipes/history/${reipeId}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};
export const getStepwiseOutput = async (historyId: string, stepNo: string) => {
  const response = await fetch(`${BASE_URL}/recipes/stepwise_op?id=${historyId}&step_number=${stepNo}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};
export const deleteRecipe = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/recipes/`, {
    method: "DELETE",
    body: payload,
    headers: myHeaders
  });

  return response;
};
export const exicutePartialRecipe = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/recipes/execute/workflow`, {
    method: "POST",
    body: payload,
    headers: myHeaders
  });

  return response;
};

export const shareRecipe = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/administration/notification`, {
    method: "POST",
    body: payload,
    headers: myHeaders
  });
  return response;
};
export const getShareGroupList = async () => {
  const response = await fetch(`${BASE_URL}/administration/user_grouplist`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const moveRecipe = async (payload: string) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/recipes/`, {
    method: "PUT",
    body: payload,
    headers: myHeaders
  });

  return response;
};

export const scheduleRecipe = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/recipes/schedule`, {
    method: "POST",
    body: payload,
    headers: myHeaders
  });

  return response;
};
export const removeSchedule = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/recipes/schedule`, {
    method: "DELETE",
    body: payload,
    headers: myHeaders
  });

  return response;
};

export const removeScheduleById = async (recipeId: number, scheduleId: string) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  return fetch(`${BASE_URL}/recipes/schedule`, {
    method: "DELETE",
    body: JSON.stringify({ id: recipeId, schedule_id: scheduleId }),
    headers: myHeaders,
  });
};
export const semanticSearchHistory = async (query: string, limit: number = 5, status?: string) => {
  const params = new URLSearchParams({ q: query, limit: String(limit) });
  if (status) {
    params.append("status", status);
  }
  const response = await fetch(`${BASE_URL}/recipes/history/search/?${params.toString()}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const aiGeneratedRecipe = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  const response = await fetch(`${BASE_URL}/generate_recipe`, {
    method: "POST",
    body: payload,
    headers: myHeaders
  });

  return response;
};
