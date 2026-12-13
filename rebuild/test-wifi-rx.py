"""Compile the MTWiFi receive and vendor-action decisions with host-side stubs."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

root = Path("package/mtk/drivers/mt_wifi7/src/mt_wifi")
ap = (root / "ap/ap_data.c").read_text()
qos = (root / "common/qos.c").read_text()


def fragment(text, start, end):
    pos = text.index(start)
    return text[pos:text.index(end, pos)]


consume = fragment(ap, "static INT ap_consume_null_frame(", "INT ap_ieee_802_3_data_rx(")
rx = ap[ap.index("INT ap_ieee_802_11_data_rx("):]
# Include the actual length checks, with the hardware BA setup omitted.
header = fragment(rx, "if (pRxBlk->DataSize > hdr_len)", "UserPriority =")
qos_control = fragment(rx, "if (pRxBlk->DataSize > 2)", "pRxBlk->UserPriority =")
ht_control = fragment(rx, "if (pFmeCtrl->Order)", "/* 4. skip HW padding */")
assert ap.count("return ap_consume_null_frame(pAd, pRxBlk);") == 5
dispatch = fragment(qos, "if (Elem->MsgLen < LENGTH_802_11 + 1 + 3)", "pdabs_frame =")
constants = "\n".join(line for line in (root / "include/qos.h").read_text().splitlines()
                      if line.startswith(("#define DSCP_POLICY_", "#define QOS_ACT_FRM_OUI_TYPE",
                                          "#define MTK_OUI_LEN")))
code = r"""
#include <assert.h>
#include <string.h>
#define TRUE 1
#define FALSE 0
#define FC_TYPE_DATA 2
#define SUBTYPE_DATA_NULL 4
#define SUBTYPE_QOS_NULL 12
#define LENGTH_802_11 24
#define MTWF_DBG(...) ((void)0)
#define RELEASE_NDIS_PACKET(ad, pkt, status) (++released)
#define INC_COUNTER64(value) (++(value))
typedef int INT;
typedef struct { int Type, SubType, MoreFrag, Order; } FRAME_CONTROL;
typedef struct { struct { int RxDataNullCnt, RxQosNullCnt; } WlanCounters; } RTMP_ADAPTER;
struct _RX_BLK { FRAME_CONTROL *FC; int FN, DataSize; };
static int released;
""" + consume + r"""
static int receive(int subtype, int length, int order, int fragment)
{
    RTMP_ADAPTER ad = {0}, *pAd = &ad;
    FRAME_CONTROL fc = {2, subtype, 0, order}, *pFmeCtrl = &fc;
    struct _RX_BLK rx = {&fc, fragment, length}, *pRxBlk = &rx;
    unsigned char data[64], *pData = data;
    int hdr_len = LENGTH_802_11;
#ifdef TXRX_STAT_SUPPORT
    struct { int rx_invalid_small_pkt_drop; } counters = {0}, *tr_cnt = &counters;
#endif
""" + header + qos_control + ht_control + r"""
    return 2; /* ordinary payload continues */
}
""" + constants + r"""
#define NdisEqualMemory(a,b,n) (memcmp(a,b,n) == 0)
#define receive_qos_action_frame(...) (++received)
#undef MTWF_DBG
#define MTWF_DBG(ad, cat, sub, lvl, fmt, ...) \
    do { if (strstr(fmt, "frame len check error")) ++errors; } while (0)
static unsigned char WFA_OUI[] = {0x50, 0x6f, 0x9a};
static int errors, received, dabs;
struct action { int MsgLen; unsigned char Msg[80]; };
static void parse(struct action *Elem)
{
    unsigned char *pOUI = Elem->Msg + LENGTH_802_11 + 1;
#ifdef MSCS_PROPRIETARY
    unsigned char mtk_oui[] = {0x00, 0x0c, 0xe7};
    typedef unsigned char FRAME_DABS_ACTION[56];
#endif
""" + dispatch + r"""
        ++dabs;
#endif
    }
}
int main(void)
{
    assert(receive(4, 24, 0, 0) == TRUE);
    assert(receive(12, 26, 0, 0) == TRUE);
    assert(receive(12, 30, 1, 0) == TRUE);
    assert(receive(12, 32, 1, 0) == TRUE);
    assert(released == 4);
    assert(receive(4, 23, 0, 0) == FALSE);
    assert(receive(12, 24, 0, 0) == FALSE);
    assert(receive(12, 25, 0, 0) == FALSE);
    assert(receive(12, 26, 1, 0) == FALSE);
    assert(receive(12, 29, 1, 0) == FALSE);
    assert(receive(4, 24, 0, 1) == FALSE);
    assert(receive(0, 24, 0, 0) == FALSE);
    assert(receive(8, 26, 0, 0) == FALSE);
    assert(receive(8, 48, 0, 0) == 2);
    assert(released == 4);

    struct action msg = {0};
    unsigned char *oui = msg.Msg + 25;
    for (msg.MsgLen = 0; msg.MsgLen <= 80; ++msg.MsgLen)
        parse(&msg);
    assert(!errors && !dabs && !received);
    memcpy(oui, WFA_OUI, 3);
    oui[3] = QOS_ACT_FRM_OUI_TYPE;
    oui[4] = DSCP_POLICY_QRY;
    for (msg.MsgLen = 0; msg.MsgLen < 30; ++msg.MsgLen)
        parse(&msg);
    assert(!received);
    parse(&msg);
    assert(received == 1);
    memcpy(oui, "\x00\x0c\xe7", 3);
    msg.MsgLen = 27;
    parse(&msg);
    assert(!errors && !dabs);
    msg.MsgLen = 28;
    parse(&msg);
    msg.MsgLen = 56;
    parse(&msg);
#ifdef MSCS_PROPRIETARY
    assert(errors == 1 && dabs == 1);
#else
    assert(!errors && !dabs);
#endif
}
"""
with TemporaryDirectory() as tmp:
    binary = Path(tmp) / "wifi-test"
    for flags in ([], ["-DMSCS_PROPRIETARY"], ["-DMSCS_PROPRIETARY", "-DTXRX_STAT_SUPPORT"]):
        run(["cc", "-Wall", "-Werror", *flags, "-x", "c", "-", "-o", binary],
            input=code, text=True, check=True)
        run([binary], check=True)
print("MTWiFi: null frame ownership, malformed headers, WFA and DABS dispatch passed")

