import React from 'react';
import {Text,View} from 'react-native';
import type {BarsProps} from '@trickee/driver-product/ui';
import {earningsStyles as s} from './EarningsControls';

export function FinancialBars({title,unit,points}:BarsProps) {
  const maximum=Math.max(1,...points.map(p=>Math.abs(p.value||0)));
  return <View style={s.card}><Text accessibilityRole="header" style={s.title}>{title} · {unit}</Text>
    {!points.length&&<Text style={s.text}>No eligible values. Review required inputs.</Text>}
    {points.map((point,i)=><View key={i} style={{marginVertical:7}}>
      <Text style={s.text}>{point.label}: {point.value===null?'Unavailable':`${point.value.toLocaleString(undefined,{maximumFractionDigits:2})} ${unit}`}</Text>
      {point.value!==null&&<View accessible={false} style={{height:12,flexDirection:'row',marginTop:4}}><View style={{width:'50%',alignItems:'flex-end',borderRightWidth:1,borderRightColor:'#94a3b8'}}><View style={{height:10,width:`${point.value<0?Math.abs(point.value)/maximum*100:0}%`,backgroundColor:'#f6ae78'}}/></View><View style={{width:'50%'}}><View style={{height:10,width:`${point.value>0?point.value/maximum*100:0}%`,backgroundColor:'#56d4b1'}}/></View></View>}
    </View>)}
  </View>;
}
