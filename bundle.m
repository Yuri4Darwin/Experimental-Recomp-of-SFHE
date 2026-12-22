#include <Python.h>
#import <Foundation/Foundation.h>

static void check(PyStatus status){
    if(PyStatus_Exception(status))Py_ExitStatusException(status);
}
int main(int argc,char **argv){
 @autoreleasepool {
    NSString *root=NSBundle.mainBundle.resourcePath;
    NSString *air=[root stringByAppendingPathComponent:@"analysis/recomp/air"];
    NSString *script=[air stringByAppendingPathComponent:@"preview.py"];
    PyConfig config;
    PyConfig_InitIsolatedConfig(&config);
    config.site_import=0;
    config.write_bytecode=0;
    config.parse_argv=0;
    config.module_search_paths_set=1;
    check(PyConfig_SetBytesString(&config,&config.home,root.fileSystemRepresentation));
    check(PyConfig_SetBytesString(&config,&config.run_filename,script.fileSystemRepresentation));
    for(NSString *path in @[air,[root stringByAppendingPathComponent:@"stdlib.zip"],NSBundle.mainBundle.privateFrameworksPath]){
        wchar_t *wide=Py_DecodeLocale(path.fileSystemRepresentation,NULL);
        if(!wide)return 1;
        check(PyWideStringList_Append(&config.module_search_paths,wide));
        PyMem_RawFree(wide);
    }
    int n=1;
    argv[0]=(char*)script.fileSystemRepresentation;
    for(int i=1;i<argc;i++)if(strncmp(argv[i],"-psn_",5))argv[n++]=argv[i];
    check(PyConfig_SetBytesArgv(&config,n,argv));
    check(Py_InitializeFromConfig(&config));
    PyConfig_Clear(&config);
    return Py_RunMain();
 }
}
