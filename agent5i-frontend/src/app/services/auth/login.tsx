import { BASE_URL } from "@/app/services/config";

export const getLogin = async (payload: FormData) => {
  const response = await fetch(
    `${BASE_URL}/administration/login?format=json`,
    {
      method: "POST",
      body: payload,
    },
  );
  const jsonData = await response.json();
  return jsonData;
};
