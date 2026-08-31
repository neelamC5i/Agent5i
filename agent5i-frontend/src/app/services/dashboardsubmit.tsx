import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

export const postSubmit = async (payload: FormData) => {
	const myHeaders = new Headers();
	myHeaders.append(
		"Authorization",
		`Bearer ${cookieUtils.get("access-token")}`
	);
	const response = await fetch(`${BASE_URL}/agents/execute`, {
		method: "POST",
		body: payload,
		headers: myHeaders
	});
	const jsonData = await response.json();
	return jsonData;
};

export const postSubmitStream = async (
	payload: FormData,
	onChunk: (content: string) => void,
	onDone: (data: { session_id: string; message: string; metainfo: unknown }) => void,
	onError: (err: Error) => void
): Promise<void> => {
	const myHeaders = new Headers();
	myHeaders.append(
		"Authorization",
		`Bearer ${cookieUtils.get("access-token")}`
	);

	const response = await fetch(`${BASE_URL}/agents/execute/stream`, {
		method: "POST",
		body: payload,
		headers: myHeaders
	});

	if (!response.ok || !response.body) {
		throw new Error(`Stream request failed: ${response.status}`);
	}

	const reader = response.body.getReader();
	const decoder = new TextDecoder();
	let buffer = "";

	try {
		while (true) {
			const { done, value } = await reader.read();
			if (done) break;
			buffer += decoder.decode(value, { stream: true });
			const parts = buffer.split("\n\n");
			buffer = parts.pop() ?? "";
			for (const part of parts) {
				if (!part.startsWith("data: ")) continue;
				const data = JSON.parse(part.slice(6));
				if (data.type === "chunk") onChunk(data.content);
				else if (data.type === "done") onDone(data);
				else if (data.type === "error") onError(new Error(data.message));
			}
		}
	} finally {
		reader.releaseLock();
	}
};
