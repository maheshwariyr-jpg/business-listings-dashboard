import { useEffect, useState } from 'react';

/**
 * Run `load(signal)` whenever `key` changes or `reload()` is called.
 * A superseded request is aborted and its result ignored, so a slow, older
 * response can never overwrite a newer one. While loading, `data` still holds
 * the previous result.
 */
export default function useApi(load, key) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState({ requestKey: null, data: null, error: null });
  const requestKey = `${attempt}:${key}`;

  useEffect(() => {
    const controller = new AbortController();
    const settle = (data, error) => {
      if (!controller.signal.aborted) setResult({ requestKey, data, error });
    };
    load(controller.signal).then(
      (data) => settle(data, null),
      (error) => settle(null, error),
    );
    return () => controller.abort();
    // `load` is a new function on every render; `key` describes everything it reads.
  }, [requestKey]);

  const loading = result.requestKey !== requestKey;
  return {
    data: result.data,
    error: loading ? null : result.error,
    loading,
    reload: () => setAttempt((value) => value + 1),
  };
}
