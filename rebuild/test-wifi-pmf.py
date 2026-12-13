#!/usr/bin/env python3
"""Run from an isolated mt_wifi7 tree with the base C file and the new patch."""
import sys, subprocess, re, tempfile
from pathlib import Path
src, patch = map(lambda x: Path(x).resolve(), sys.argv[1:3])
def read(name):
    return (src / 'mt_wifi' / name).read_bytes().decode('latin1')
def part(s, a, b):
    i=s.index(a)
    return s[i:s.index(b,i)+len(b)] + '\n'
def macros(s, names):
    return '\n'.join(x for x in s.splitlines() if x.startswith('#define ') and x.split()[1].split('(')[0] in names.split())+'\n'
cmd=read('include/mcu/mt_cmd.h')
uni=read('include/hw_ctrl/cmm_fw_uni_cmd.h')
hw=read('include/hw_ctrl.h')
sec=read('include/common/security/sec_cmm.h')
wpa=read('include/common/security/dot11i_wpa.h')
fw=read('chip/mcu/fw_cmd.c')
pre=r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error Test requires little endian
#endif
typedef uint8_t UINT8, UCHAR;
typedef uint16_t UINT16;
typedef uint32_t UINT32;
typedef int32_t INT32;
#define IN
#define OUT
#define GNU_PACKED __attribute__((packed))
#define os_move_mem memmove
#define os_zero_mem(p,n) memset((p),0,(n))
#define cpu2le16(x) ((UINT16)(x))
#define le2cpu16(x) ((UINT16)(x))
#define MTWF_DBG(...) ((void)0)
#define MT7992
#define DOT11W_PMF_SUPPORT
#define CONFIG_AP_SUPPORT
#define SOFT_BIP_GMAC
#define NDIS_STATUS_SUCCESS 0
#define NDIS_STATUS_FAILURE -1
#define BCN_PROT_EN_SW_MODE 1
#define UNI_CMD_STAREC_INSTALL_KEY_V2 0x11
#define WTBL_SECURITY_KEY_V2 17
#define MAC_ADDR_LEN 6
struct _RTMP_CHIP_CAP {UINT8 bcn_prot_sup;};
#define hc_get_chip_cap(p) ((struct _RTMP_CHIP_CAP *)(p))
'''
pre+=macros(wpa, 'LEN_TKIP_MIC LEN_WPA_TSC LEN_CCMP128_TK LEN_BIP128_IGTK LEN_WEP40 LEN_WEP104 LEN_WEP128')
pre+=part(hw,'typedef enum _SEC_ASIC_KEY_OPERATION','} ASIC_SEC_INFO, *PASIC_SEC_INFO;')
pre+=macros(hw, 'IS_REMOVEKEY_OPERATION')
pre+=part(sec,'typedef enum _SEC_CIPHER_MODE','} SEC_CIPHER_MODE;')
pre+=part(sec,'#define IS_CIPHER_NONE(', '#define IS_CIPHER_BIP_GMAC256(')
pre=pre[:pre.rindex('#define IS_CIPHER_BIP_GMAC256(')]+macros(sec,'IS_CIPHER_BIP_GMAC256')
pre+=part(cmd,'enum ENUM_SEC_CIPHER_ID_T {','};')
pre+=macros(cmd,'CMD_SEC_KEY_ADD_KEY_OP CMD_SEC_KEY_REMOVE_KEY_OP')
pre+=part(cmd,'typedef struct GNU_PACKED _CMD_WTBL_SECURITY_KEY_V2_T','*P_CMD_WTBL_SECURITY_KEY_V2_T;')
pre+=part(uni,'typedef struct GNU_PACKED _UNI_CMD_WTBL_SEC_CIPHER_GENERAL_T','*P_UNI_CMD_WTBL_SEC_CIPHER_GENERAL_T;')
functions=part(fw,'INT32 fill_key_install_uni_cmd_dynsize_check_v2(', 'return fill_uni_cmd_wtbl_key_info_struc_v2(hdev_ctrl, asic_sec_info, wtbl_security_key_ptr);')+'}\n'
body=r'''
typedef CMD_WTBL_SECURITY_KEY_V2_T Header;
typedef UNI_CMD_WTBL_SEC_CIPHER_GENERAL_T Record;
_Static_assert(sizeof(Header)==8 && sizeof(Record)==48, "V2 layout");
static int check(const char *name, int g, int i, int b, int rekey, int bad) {
    ASIC_SEC_INFO s={0};
    struct _RTMP_CHIP_CAP chip={.bcn_prot_sup=1};
    s.Operation=SEC_ASIC_ADD_GROUP_KEY; s.Direction=SEC_ASIC_KEY_TX;
    if (!strcmp(name,"PTK")) {s.Operation=SEC_ASIC_ADD_PAIRWISE_KEY; s.Direction=SEC_ASIC_KEY_BOTH;}
    if (!strcmp(name,"remove")) s.Operation=SEC_ASIC_REMOVE_GROUP_KEY;
    s.Wcid=135; s.Wcid2=136;
    if (g) {
        s.Cipher|=1U<<SEC_CIPHER_CCMP128; s.Key.KeyLen=16;
        s.KeyIdx=rekey?2:1; memset(s.Key.Key,0x11,16);
    }
    if (i || b) s.Cipher|=1U<<SEC_CIPHER_BIP_CMAC128;
    if (i) {s.IGTKKeyLen=16; s.igtk_key_idx=rekey?5:4; memset(s.IGTK,0x22,16);}
    if (b) {s.bigtk_key_len=16; s.bigtk_key_idx=rekey?7:6; memset(s.bigtk,0x33,16);}
    if (bad==1) s.Key.KeyLen=15;
    if (bad==2) s.IGTKKeyLen=15;
    if (bad==3) s.bigtk_key_len=15;
    UINT32 n=0;
    assert(fill_key_install_uni_cmd_dynsize_check_v2(&s,&n)==0);
    Header *h=calloc(1,sizeof(*h)+n);
    assert(h);
    int rc=fill_key_install_uni_cmd_v2(&chip,&s,1,h);
    assert(h->u2Length==sizeof(*h)+n);
    if (bad) {assert(rc!=0 && !h->ucEntryCount); free(h); printf("%s rejected\n",name); return 0;}
    assert(rc==0);
    if (IS_REMOVEKEY_OPERATION((&s))) {
        assert(h->ucAddRemove==CMD_SEC_KEY_REMOVE_KEY_OP && h->ucEntryCount==0);
        free(h); puts("remove unchanged"); return 0;
    }
    assert(n==(g+i+b)*sizeof(Record));
    Record *k=(void *)h->aucBuffer;
    int mask=0;
    printf("%s slots=%u entries=%u ids=", name, (unsigned)(n/sizeof(*k)), h->ucEntryCount);
    for(int j=0;j<h->ucEntryCount;j++) {
        assert(k[j].u2WlanIndex==s.Wcid && h->u2RekeyWlanIdx2==s.Wcid2);
        assert(k[j].ucKeyLength==16 && k[j].ucSubLength==sizeof(*k));
        unsigned id=k[j].ucCipherId;
        printf("%s%u", j?",":"",id);
        switch(id) {
        case SEC_CIPHER_ID_CCMP128:
            mask|=1; assert(k[j].ucKeyIdx==s.KeyIdx && !memcmp(k[j].aucKeyMaterial,s.Key.Key,16)); break;
        case SEC_CIPHER_ID_BIP_CMAC_128:
            mask|=2; assert(k[j].ucKeyIdx==s.igtk_key_idx && !memcmp(k[j].aucKeyMaterial,s.IGTK,16)); break;
        case SEC_CIPHER_ID_BCN_PROT_CMAC_128:
            mask|=4; assert(k[j].ucKeyIdx==s.bigtk_key_idx && !memcmp(k[j].aucKeyMaterial,s.bigtk,16)); break;
        default: abort();
        }
    }
    assert(h->ucAddRemove==CMD_SEC_KEY_ADD_KEY_OP);
    int good=mask==(g|i*2|b*4) && h->ucEntryCount==g+i+b;
    printf(" %s\n",good?"OK":"MISSING");
    if (BASE && g && i) assert(mask==(b?4:2));
    else assert(good);
    free(h); return !good;
}
int main(void) {
    int missing=0;
    missing+=check("PMF-start",1,1,0,0,0);
    missing+=check("PMF-rekey",1,1,0,1,0);
    missing+=check("PMF-beacon",1,1,1,0,0);
    missing+=check("PMF-beacon-rekey",1,1,1,1,0);
    missing+=check("WPA2-GTK",1,0,0,0,0);
    missing+=check("PTK",1,0,0,0,0);
    missing+=check("IGTK",0,1,0,0,0);
    missing+=check("remove",1,1,0,0,0);
    if(!BASE) for(int j=1;j<=3;j++) check(j==1?"bad-GTK":j==2?"bad-IGTK":"bad-BIGTK",1,1,1,0,j);
    assert(missing==(BASE?4:0));
    return 0;
}
'''
with tempfile.TemporaryDirectory() as d:
    dest=Path(d)/'mt_wifi/common/security/cmm_sec.c'
    dest.parent.mkdir(parents=True)
    dest.write_bytes((src/'mt_wifi/common/security/cmm_sec.c').read_bytes())
    for base in (1,0):
        if not base:
            subprocess.run(['patch','--batch','--forward','--fuzz=0','-p1','-i',str(patch)],cwd=d,check=True)
        code=part(dest.read_bytes().decode('latin1'),'INT32 fill_uni_cmd_wtbl_key_info_struc_v2(', '\n}')
        (Path(d)/'test.c').write_bytes((pre+code+functions+body).encode('latin1'))
        print('original' if base else 'patched',flush=True)
        subprocess.run(['gcc','-std=gnu11','-O1','-Wall','-Werror','-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all',f'-DBASE={base}','test.c','-o','compare'],cwd=d,check=True)
        subprocess.run(['./compare'],cwd=d,check=True)
