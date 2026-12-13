#include <unistd.h>
#include <stdio.h>
#include <limits.h>
#include <stdlib.h>
int main(int argc, char **argv){
 char path[PATH_MAX+8]="/arm";
 int n=readlink("/proc/self/exe",path+4,PATH_MAX-1);
 if(n<=0)return 110;
 path[n+4]=0;
 char **a=calloc(argc+5,sizeof(char *));
 a[0]="/qemu"; a[1]="-0";a[2]=argv[0];a[3]=path;
 for(int i=1;i<argc;i++)a[i+3]=argv[i];
 execv(a[0],a);perror("emulation");return 111;
}
