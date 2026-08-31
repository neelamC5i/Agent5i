import { BASE_URL } from "./config";
import { cookieUtils } from "@/lib/cookieUtils";

export const getTools = async () => {
  const response = await fetch(`${BASE_URL}/tools/tools`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};
