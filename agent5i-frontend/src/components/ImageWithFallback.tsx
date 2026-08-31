import React, { useState, useEffect } from "react";

const ImageWithFallback = (props: any) => {
  const { src, alt, fallbackText, ...rest } = props;
  const [error, setError] = useState(!src); // Initialize to true if src is missing

  // Reset error state if src changes from undefined/null to a valid value
  useEffect(() => {
    if (src) {
      setError(false);
    } else {
      setError(true);
    }
  }, [src]);

  return (
    <>
      {!error ? (
        <img {...rest} src={src} alt={alt || "Image"} onError={() => setError(true)} />
      ) : (
        <div className="text-md font-semibold text-gray-700 text-center">
          {fallbackText ? fallbackText?.substring(0, 2).toUpperCase() : (alt || "IM")?.substring(0, 2).toUpperCase()}
        </div>
      )}
    </>
  );
};

export default ImageWithFallback;
