import { marked } from "marked";

const TestAgent = ({ exicutedResult, selectedNode, executionError }: any) => {
  return (
    <div className="mt-2 border-t-2">
      {exicutedResult && (
        <div>
          <div>
            <p
              style={{
                wordWrap: "break-word",
                whiteSpace: "pre-wrap"
              }}
              dangerouslySetInnerHTML={{
                __html: marked(exicutedResult?.[selectedNode].slice(0, 5000))
              }}
            ></p>
          </div>
        </div>
      )}
      {executionError && (
        <div className="mt-2 text-red-600">
          <label className="font-semibold text-lg">Error:</label>
          <pre className="whitespace-pre-wrap break-words">{executionError}</pre>
        </div>
      )}
    </div>
  );
};

export default TestAgent;
