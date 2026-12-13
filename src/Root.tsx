import {AbsoluteFill, Composition, Sequence, Still, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {cl, FONT, inOutCubic, pop, shakeAt} from './kit';

const ink = '#273452';
const cream = '#fff9db';
const teal = '#127e78';
const coral = '#fa5636';

// 原创纸片小鸟，脚底为 (0,0)。
const Bird = ({left=false, squish=0}: {left?:boolean;squish?:number}) =>
  <g transform={'scale('+(left?-1:1)*(1+squish)+' '+(1-squish)+')'} stroke={ink} strokeWidth="5" strokeLinejoin="round">
    <path d="M-24 -17v14h12 M12 -17v14h12" strokeLinecap="round"/>
    <path d="M-39 -47l-24 -3 24 22 M27 -58l31 13 -29 9" fill="#ffb529"/>
    <path d="M-42 -30Q-42 -79 1 -79Q37 -79 37 -36Q37 -12 -4 -12Q-42 -12 -42 -30" fill={cream}/>
    <path d="M-42 -56Q-50 -94 -5 -93Q33 -94 36 -68L56 -64Q64 -53 40 -53Z" fill={coral}/>
    <path d="M-26 -79l12 -3" stroke={cream} strokeLinecap="round"/>
    <circle cx="17" cy="-43" r="5" fill={ink} stroke="none"/>
    <path d="M-35 -35q30 -34 28 0q-5 24 -28 0" fill="#ffc050"/>
  </g>;

const Sky = () => <g>
  <rect width="960" height="540" fill="#97dbd3"/>
  <circle cx="749" cy="132" r="82" fill="#fff3b7"/>
  {[[-60,80],[385,150],[787,193]].map(([x,y])=>
    <path key={x} transform={'translate('+x+' '+y+')'} fill="#fff8da" d="M0 0q24 -35 69 -25q36 -57 95 0q44 -8 70 25Z"/>)}
  <path d="M0 316L181 214L356 353L601 205L756 321L960 241V540H0Z" fill="#66b6ad"/>
  <path d="M0 404Q145 251 390 386T960 300V540H0Z" fill="#379692"/>
  <path d="M0 410H960V540H0Z" fill={teal}/>
</g>;

const Jump = ({attempt}: {attempt:number}) => {
  const f = useCurrentFrame();
  const {fps,durationInFrames} = useVideoConfig();
  const hit = attempt===3 ? 95 : durationInFrames - 9;
  const u = interpolate(f,[10,hit],[0,1],cl);
  const pan = attempt===3 ? interpolate(f,[hit+50,hit+114],[0,477],{...cl,easing:inOutCubic}) : 0;
  const squash = interpolate(f,[0,8,13,hit-1,hit+2,hit+9],[0,.23,0,0,.36,0],cl);
  const x=232+u*(attempt===1?230:attempt===2?300:112);
  const y=207+203*u*u-109*Math.sin(u*Math.PI);
  return <AbsoluteFill>
    <svg width="960" height="540">
      <Sky/>
      <g transform={'translate('+pan+' '+shakeAt(f*30/fps,[[hit/2,9]])+')'}>
        <path d="M-600 410H1100V570H-550Z" fill="#175567"/>
        <path d="M-600 410H1100" stroke="#fbd377" strokeWidth="13"/>
        <path d="M-58 207H293V410H-55Z" fill="#344468"/>
        <path d="M-58 204H293" stroke="#ffce67" strokeWidth="14" strokeLinecap="round"/>
        {[...Array(8)].map((_,i)=><g key={i} transform={'translate('+(-102-i*48)+' '+(207+i*25)+')'}>
          <rect width="54" height={205-i*25} fill="#344468"/>
          <path d="M0 0h55" stroke="#ffce67" strokeWidth="12" strokeLinecap="round"/>
        </g>)}
        <path d="M-435 381V268L-67 97V202M-288 191V329M-178 138V254" fill="none" stroke={ink} strokeWidth="9"/>
        <path d="M-460 282L-62 89" stroke={coral} strokeWidth="16" strokeLinecap="round"/>
        <path d="M45 280H218M95 319H144M157 319H179" stroke="#4a6285" strokeWidth="15" strokeLinecap="round"/>
        <g transform={'translate('+x+' '+y+') rotate('+(Math.sin(u*Math.PI)*[0,18,360,-15][attempt])+')'}>
          <Bird left={pan>0 || f>hit+17} squish={squash}/>
          {f>hit && f<hit+14 && [-1,1].map(i=><path key={i} d="M0 0l15 -22" transform={'translate('+i*(40+3*(f-hit))+' -10) scale('+i+' 1)'} stroke={cream} strokeWidth="7"/>)}
        </g>
      </g>
    </svg>
    <div style={{position:'absolute',left:43,top:34,color:ink,font:'900 36px '+FONT,transform:'scale('+pop(f/2,-4)+')'}}>第 {attempt} 跳</div>
  </AbsoluteFill>;
};

const Plate = () => <>
  <Sequence name="试跳" durationInFrames={75}><Jump attempt={1}/></Sequence>
  <Sequence name="再来一次" from={75} durationInFrames={75}><Jump attempt={2}/></Sequence>
  <Sequence name="落地，停一下，往左看" from={150} durationInFrames={330}><Jump attempt={3}/></Sequence>
</>;

const Sticker = () => <svg width="240" height="240"><g transform={'translate(120 '+(224-14*Math.abs(Math.sin(useCurrentFrame()/16)))+') scale(2)'}><Bird left/></g></svg>;

const Cover = () => {
  const {width,height} = useVideoConfig();
  const tall = width<height, medium = width/height===4/3;
  return <AbsoluteFill style={{background:'#98dfd5',fontFamily:FONT,color:ink}}>
    <svg width={width} height={height}>
      <circle cx={width*(tall?.47:.73)} cy={height*(tall?.59:.48)} r={width*(tall?.35:.21)} fill="#ffdd77"/>
      <g transform={'translate('+width*(tall?.46:medium?.71:.72)+' '+height*(tall?.76:medium?.8:.71)+') rotate(12) scale('+(tall?5:medium?4:4.6)+')'}><Bird left/></g>
    </svg>
    <div style={{position:'absolute',left:'7%',top:tall?'8%':medium?'10%':'18%',fontWeight:900,fontSize:tall?119:115,lineHeight:1.1,letterSpacing:-5}}>
      我跳了<br/><span style={{color:'#b63126',fontSize:'1.28em'}}>三次？</span>
    </div>
  </AbsoluteFill>;
};
export const Root = () => <>
  <Composition id="Jump" component={Plate} fps={60} width={960} height={540} durationInFrames={480}/>
  <Composition id="Sticker" component={Sticker} fps={60} width={240} height={240} durationInFrames={480}/>
  <Still id="Wide" component={Cover} width={1600} height={900}/>
  <Still id="Tall" component={Cover} width={900} height={1200}/>
  <Still id="Classic" component={Cover} width={1200} height={900}/>
</>;
