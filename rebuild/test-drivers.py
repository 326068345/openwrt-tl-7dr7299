import subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory
wf=Path('package/mtk/drivers/warp/src/mcu/warp_fwdl.c').read_text()
start=wf.index('static int warp_fw_init')
block=wf[wf.index('char bin_name[100]',start):wf.index('warp_dbg(WARP_DBG_INF',start)]
ap=Path('package/mtk/drivers/mt_wifi7/src/mt_wifi/ap/ap.c').read_text()
i=ap.index('/* The MT7992 driver has no CCK');j=ap.index(';',i)
guard=ap[i:j+1]
c='''
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdarg.h>
struct {struct {int ver, sub_ver;} wed; int idx;} state,*warp=&state;
static int forced_error,errors,calls;
static int checked_snprintf(char *s, size_t n, const char *fmt, ...) {
 if(forced_error)return -1;
 va_list args;va_start(args,fmt);int len=vsnprintf(s,n,fmt,args);va_end(args);return len;
}
#define snprintf checked_snprintf
#define warp_dbg(...) (++errors)
#define WARP_CHIP_SET chipname
static int name(const char *chipname, const char *want) {
'''+block+'''
 assert(want && !strcmp(bin_name,want));
 return 0;
err_out:
 assert(!want);
 return -1;
}
#define IS_MT7992(p) ((p)==0x7992)
#define TxCCKStreamCtrl(a,b,c) (++calls)
static void start_ap(int pAd) {
'''+guard+'''
}
int main(void) {
 start_ap(0x7992);assert(calls==0);start_ap(0x7996);assert(calls==1);
 warp->idx=1;warp->wed.ver=2;warp->wed.sub_ver=0;
 assert(name("mt7988","mt7988_WOCPU1_RAM_CODE_release.bin")==0);
 warp->wed.sub_ver=1;assert(name("mt7988","7988_WOCPU1_RAM_CODE_release.bin")==0);
 warp->wed.ver=3;warp->idx=0;assert(name("mt7988","7988_WOCPU0_RAM_CODE_release.bin")==0);assert(!errors);
 assert(name("mt",NULL)==-1);assert(name("x",NULL)==-1);
 char oversized[110];memset(oversized,'a',sizeof(oversized));oversized[0]='m';oversized[1]='t';oversized[109]=0;
 assert(name(oversized,NULL)==-1);
 forced_error=1;assert(name("mt7988",NULL)==-1);assert(errors==4);
 return 0;
}'''
with TemporaryDirectory() as d:
 p=Path(d);(p/'test.c').write_text(c)
 sp.run(['cc','-Wall','-Werror',p/'test.c','-o',p/'test'],check=True);sp.run([p/'test'],check=True)
print('CCK: MT7992 skips startup call; other chipset retains call')
print('WARP: WED 2.0, 2.1 and 3 filenames correct, no error logs; invalid chipset, truncation and formatter failure abort')
