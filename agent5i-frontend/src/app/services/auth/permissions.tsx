import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

export const getPermissions = async () => {
  const response = await fetch(`${BASE_URL}/administration/user/permissions`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`
    }
  });
  const jsonData = await response.json();
  return jsonData;
};
