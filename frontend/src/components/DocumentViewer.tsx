import { useEffect, useRef, useState } from "react";
import { Image as KonvaImage, Layer, Rect, Stage } from "react-konva";

import type { OCRBlock } from "@/types";

function useHtmlImage(src: string | null) {
  const [state, setState] = useState<{ src: string | null; image: HTMLImageElement | null }>({
    src: null,
    image: null,
  });
  useEffect(() => {
    if (!src) return;
    const img = new window.Image();
    img.onload = () => setState({ src, image: img });
    img.onerror = () => setState({ src, image: null });
    img.src = src;
    return () => {
      img.onload = null;
      img.onerror = null;
    };
  }, [src]);
  return state.src === src ? state.image : null;
}

interface DocumentViewerProps {
  imageUrl: string | null;
  naturalWidth: number;
  naturalHeight: number;
  blocks: OCRBlock[];
  selectedBlockId?: string | null;
  onSelectBlock?: (block: OCRBlock) => void;
  zoom?: number;
}

const TEXT_COLOR = "#2dd4bf";
const TABLE_COLOR = "#a78bfa";
const SELECTED_COLOR = "#fb923c";

export function DocumentViewer({
  imageUrl,
  naturalWidth,
  naturalHeight,
  blocks,
  selectedBlockId,
  onSelectBlock,
  zoom = 1,
}: DocumentViewerProps) {
  const image = useHtmlImage(imageUrl);
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(800);

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    const observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (width) setContainerWidth(width);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const natural = naturalWidth > 0 ? naturalWidth : image?.naturalWidth ?? 800;
  const naturalHeightValue = naturalHeight > 0 ? naturalHeight : image?.naturalHeight ?? 1000;
  const scale = ((containerWidth - 24) * zoom) / natural;

  return (
    <div className="viewer-canvas" ref={containerRef}>
      {image ? (
        <Stage width={natural * scale} height={naturalHeightValue * scale}>
          <Layer listening>
            <KonvaImage image={image} width={natural * scale} height={naturalHeightValue * scale} />
            {blocks
              .filter((block) => Array.isArray(block.bbox) && block.bbox.length === 4)
              .map((block) => {
                const [x0, y0, x1, y1] = block.bbox;
                const selected = block.block_id === selectedBlockId;
                const isTable = block.type === "table";
                return (
                  <Rect
                    key={block.block_id}
                    x={x0 * scale}
                    y={y0 * scale}
                    width={Math.max(2, (x1 - x0) * scale)}
                    height={Math.max(2, (y1 - y0) * scale)}
                    stroke={selected ? SELECTED_COLOR : isTable ? TABLE_COLOR : TEXT_COLOR}
                    strokeWidth={selected ? 2.5 : 1.4}
                    dash={isTable ? [6, 4] : undefined}
                    fill={selected ? "rgba(251, 146, 60, 0.14)" : "transparent"}
                    onClick={() => onSelectBlock?.(block)}
                    onTap={() => onSelectBlock?.(block)}
                    onMouseEnter={(event) => {
                      const container = event.target.getStage()?.container();
                      if (container) container.style.cursor = "pointer";
                    }}
                    onMouseLeave={(event) => {
                      const container = event.target.getStage()?.container();
                      if (container) container.style.cursor = "default";
                    }}
                  />
                );
              })}
          </Layer>
        </Stage>
      ) : (
        <div className="viewer-empty">暂无可用页面图像</div>
      )}
    </div>
  );
}
