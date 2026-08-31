export const BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL;
// export const BASE_URL_NEW = process.env.NEXT_PUBLIC_API_BASE_URL_NEW || 'http://localhost:3001/api';

// export const accessToken = async () => {
//   const myHeaders = new Headers();
//   myHeaders.append("Content-Type", "application/json");

//   const raw = JSON.stringify({
//     refresh: cookieUtils.get("refresh-token")
//   });

//   const requestOptions = {
//     method: "POST",
//     headers: myHeaders,
//     body: raw,
//     redirect: "follow" as RequestRedirect
//   };

//   if (!BASE_URL) {
//     throw new Error("BASE_URL is not defined");
//   }

//   try {
//     const response = await fetch(`${BASE_URL}/administration/token/refresh`, requestOptions);
//     if (!response.ok) {
//       throw new Error(`HTTP error! Status: ${response.status}`);
//     }
//     return await response.json();
//   } catch (error) {
//     console.error("Error fetching access token:", error);
//     throw error;
//   }
// };
