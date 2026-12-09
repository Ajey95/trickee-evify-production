"use client";
import {useParams} from "next/navigation";
import {OemWorkspace} from "@/components/finance/OemWorkspace";
export default function OemPage() {
  const {oemKey}=useParams<{oemKey:string}>();
  return <OemWorkspace key={oemKey} oem={oemKey}/>;
}
