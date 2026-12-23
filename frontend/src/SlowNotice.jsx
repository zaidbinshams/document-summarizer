import { useEffect, useState } from "react";

const DELAY = 6000;

// Appears when something takes long, so the user knows it is not stuck.
function SlowNotice() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setVisible(true), DELAY);

    return () => clearTimeout(timer);
  }, []);

  return (
    <p className="message" role="status">
      {visible &&
        "Still working. If the server was asleep, it needs about a minute to start. Each scanned page can take up to a minute too."}
    </p>
  );
}

export default SlowNotice;
