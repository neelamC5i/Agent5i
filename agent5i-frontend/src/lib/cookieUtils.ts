// import Cookies from 'js-cookie';

// // These values should always be stored in cookies for security
// const COOKIE_ONLY_KEYS = ['access-token'];

// // These values should be stored in sessionStorage due to size
// const SESSION_STORAGE_ONLY_KEYS = ['permissions', 'llmConnections'];

// const COOKIE_DEFAULTS = { 
//   expires: 1, // 1 day
//   path: '/',
//   sameSite: "Strict" as const
// };

// export const cookieUtils = {
//   // Get value from cookie or sessionStorage based on key type
//   get: (key: string) => {
//     // For authentication tokens, prioritize cookies
//     if (COOKIE_ONLY_KEYS.includes(key)) {
//       return Cookies.get(key) || null;
//     }
    
//     // For large objects, prioritize sessionStorage
//     if (SESSION_STORAGE_ONLY_KEYS.includes(key)) {
//       return sessionStorage.getItem(key) || null;
//     }
    
//     // For other keys, try cookie first then sessionStorage as fallback
//     const cookieValue = Cookies.get(key);
//     if (cookieValue) return cookieValue;
    
//     return sessionStorage.getItem(key) || null;
//   },
  
//   // Get and parse JSON value
//   getJSON: (key: string) => {
//     const value = cookieUtils.get(key);
//     if (!value) return null;
    
//     try {
//       return JSON.parse(value);
//     } catch (e) {
//       console.error(`Failed to parse JSON for key ${key}`);
//       return null;
//     }
//   },
  
//   // Set value in appropriate storage
//   set: (key: string, value: string, options = {}) => {
//     if (COOKIE_ONLY_KEYS.includes(key)) {
//       // Always store these in cookies
//       Cookies.set(key, value, { ...COOKIE_DEFAULTS, ...options });
//     } else if (SESSION_STORAGE_ONLY_KEYS.includes(key)) {
//       // Always store these in sessionStorage
//       sessionStorage.setItem(key, value);
//     } else {
//       // For other values, store in both
//       Cookies.set(key, value, { ...COOKIE_DEFAULTS, ...options });
//       sessionStorage.setItem(key, value);
//     }
//   },
  
//   // Set JSON value
//   setJSON: (key: string, value: any, options = {}) => {
//     cookieUtils.set(key, JSON.stringify(value), options);
//   },
  
//   // Remove from both storages
//   remove: (key: string, options = {}) => {
//     Cookies.remove(key, { ...COOKIE_DEFAULTS, ...options });
//     sessionStorage.removeItem(key);
//   }
// };


// Note: This is a modified version that uses sessionStorage exclusively

export const cookieUtils = {
  // Get value from sessionStorage only
  get: (key: string) => {
    return sessionStorage.getItem(key) || null;
  },
  
  // Get and parse JSON value
  getJSON: (key: string) => {
    const value = cookieUtils.get(key);
    if (!value) return null;
    
    try {
      return JSON.parse(value);
    } catch (e) {
      console.error(`Failed to parse JSON for key ${key}`);
      return null;
    }
  },
  
  // Set value in sessionStorage only
  set: (key: string, value: string) => {
    // Options parameter is kept for API compatibility but ignored
    sessionStorage.setItem(key, value);
  },
  
  // Set JSON value
  setJSON: (key: string, value: any) => {
    cookieUtils.set(key, JSON.stringify(value));
  },
  
  // Remove from sessionStorage only
  remove: (key: string) => {
    // Options parameter is kept for API compatibility but ignored
    sessionStorage.removeItem(key);
  }
};