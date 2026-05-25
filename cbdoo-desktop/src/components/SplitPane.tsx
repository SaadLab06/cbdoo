import { Group, Panel, Separator } from "react-resizable-panels";
import "./SplitPane.css";

const RATIO_KEY = "cbdoo-split-ratio";
const LEFT_ID = "left";
const RIGHT_ID = "right";

function loadLayout(): { [id: string]: number } | undefined {
  try {
    const raw = localStorage.getItem(RATIO_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === "object" && LEFT_ID in parsed) {
        return parsed;
      }
    }
  } catch {
    // ignore
  }
  return undefined;
}

function saveLayout(layout: { [id: string]: number }) {
  localStorage.setItem(RATIO_KEY, JSON.stringify(layout));
}

interface SplitPaneProps {
  left: React.ReactNode;
  right: React.ReactNode;
}

export function SplitPane({ left, right }: SplitPaneProps) {
  const defaultLayout = loadLayout() ?? { [LEFT_ID]: 40, [RIGHT_ID]: 60 };

  return (
    <Group
      className="split-pane"
      orientation="horizontal"
      defaultLayout={defaultLayout}
      onLayoutChanged={saveLayout}
    >
      <Panel id={LEFT_ID} minSize="280px" className="split-pane__panel">
        {left}
      </Panel>
      <Separator className="split-pane__handle" />
      <Panel id={RIGHT_ID} minSize="280px" className="split-pane__panel">
        {right}
      </Panel>
    </Group>
  );
}
