import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

export const getNotification = async () => {
  const response = await fetch(`${BASE_URL}/administration/notification`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${cookieUtils.get("access-token")}`,
    },
  });
  const jsonData = await response.json();
  return jsonData;
};
export const notificationApproval = async (payload: string, id: number) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append(
    "Authorization",
    `Bearer ${cookieUtils.get("access-token")}`,
  );
  const response = await fetch(
    `${BASE_URL}/administration/notification?id=${id}`,
    {
      method: "PUT",
      body: payload,
      headers: myHeaders,
    },
  );

  return response;
};
