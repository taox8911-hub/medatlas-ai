import { useEffect, useState } from "react";

import { fetchBlob } from "@/api/client";

interface BlobState {
  path: string | null;
  url: string | null;
  error: string | null;
}

/** Fetch an authenticated binary resource and expose an object URL. */
export function useBlobUrl(path: string | null): { url: string | null; error: string | null } {
  const [state, setState] = useState<BlobState>({ path: null, url: null, error: null });

  useEffect(() => {
    let cancelled = false;
    let revoked: string | null = null;
    if (!path) return;
    fetchBlob(path)
      .then((blob) => {
        if (cancelled) return;
        revoked = URL.createObjectURL(blob);
        setState({ path, url: revoked, error: null });
      })
      .catch(() => {
        if (!cancelled) setState({ path, url: null, error: "图像加载失败" });
      });
    return () => {
      cancelled = true;
      if (revoked) URL.revokeObjectURL(revoked);
    };
  }, [path]);

  const current = state.path === path ? state : { url: null, error: null };
  return { url: current.url, error: current.error };
}
