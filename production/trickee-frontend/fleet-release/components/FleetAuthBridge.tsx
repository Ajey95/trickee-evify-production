'use client';
import {useAuth as useMainAuth} from '@/components/AuthProvider';
export function useAuth(){return {...useMainAuth(),reauthorizing:false};}
