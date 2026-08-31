export const checkForError = async (res: Response) => {
  if (res.status === 200) {
    const data = await res.json();
    return { data: JSON.stringify(data), headers: { status: 200 } };
  } else if (res.status === 403 || res.status === 401) {
    return {
      data: JSON.stringify({
        status: "Error",
        status_code: res.status,
        message: res.headers.get("failed"),
      }),
      headers: { status: res.status },
    };
  } else {
    const responseJson = await res.json();
    console.log("BE API failed with error: ", responseJson, res.url);
    const url = res.url.split("/");
    return {
      data: JSON.stringify({
        status: "Error",
        status_code: res.status,
        message:
          responseJson.message + ": " + url[url.length - 1] ||
          "Something went wrong!!!",
      }),
      headers: { status: res.status },
    };
  }
};

export const errorResponse = (e: any) => {
  return {
    data: JSON.stringify({
      status: "Error",
      message: "Something went wrong!",
      error: e,
    }),
    headers: { status: 200 },
  };
};
