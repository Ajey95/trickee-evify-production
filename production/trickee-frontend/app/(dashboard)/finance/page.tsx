"use client";
import {OemWorkspace} from "@/components/finance/OemWorkspace";
import LegacyPortfolio from "@/components/finance/LegacyPortfolio";
import {useFinance} from "@/components/finance/FinanceWorkspace";
export default function FinancePage(){const {partner}=useFinance();return partner?.history?<OemWorkspace/>:<LegacyPortfolio/>;}
