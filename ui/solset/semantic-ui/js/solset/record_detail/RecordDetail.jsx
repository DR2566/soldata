import React from "react";
import SpaseTable from "./SpaseTable";
import SnapshotList from "./SnapshotList";

export default function RecordDetail({ pid, record }) {
  return (
    <>
      <SpaseTable spase={record.metadata?.spase} uiSpase={record.ui?.spase} />
      <SnapshotList pid={pid} />
    </>
  );
}
