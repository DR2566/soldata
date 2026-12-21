import React from "react";
import ReactDOM from "react-dom";
import RecordDetail from "./RecordDetail";

const el = document.getElementById("solset-record-detail");
if (el) {
  const record = JSON.parse(el.dataset.record);
  ReactDOM.render(<RecordDetail pid={el.dataset.pid} record={record} />, el);
}
