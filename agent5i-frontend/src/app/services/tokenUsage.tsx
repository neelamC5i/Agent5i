import { BASE_URL } from "./config";
import { cookieUtils } from "@/lib/cookieUtils";

export const getTokenUsage = async (payload: any) => {
  const myHeaders = new Headers();
  myHeaders.append("Content-Type", "application/json");
  myHeaders.append(
    "Authorization",
    `Bearer ${cookieUtils.get("access-token")}`
  );

  const response = await fetch(`${BASE_URL}/administration/tokenusage`, {
    method: "POST",
    body: payload,
    headers: myHeaders
  });

  return response;
};