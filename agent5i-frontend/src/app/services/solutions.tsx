import { BASE_URL } from "./config";
import { cookieUtils } from "@/lib/cookieUtils";

export const getSolutions = async () => {
  const response = await fetch(`${BASE_URL}/recipes/?solution=true`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};

export const getSolutionInput = async (recipe_id: any) => {
  const response = await fetch(`${BASE_URL}/recipes/?id=${recipe_id}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};
