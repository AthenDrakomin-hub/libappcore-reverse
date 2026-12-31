// OPEN — Objective-C 源码结构还原（tools/objc_dump.py 自 __objc_classlist 解析）
// classes=24 categories=1

@interface VarCleanBridge : NSObject
+ (id)loadRulesNamed:inBundle:error:;   // imp=0x1000041e0 types=@40@0:8@16@24^@32
+ (id)probePathExists:isDirectory:isSymlink:;   // imp=0x100004404 types=B40@0:8@16^B24^B32
@end

@interface _TtC4OPEN23IconThemeGalleryManager : _TtCs12_SwiftObject
{
    _themes;   //  (0 bytes)
    _isLoading;   //  (0 bytes)
    _loadError;   //  (0 bytes)
    _downloadingThemeNames;   //  (0 bytes)
    session;   //  (8 bytes)
    decoder;   //  (8 bytes)
    serverBaseURL;   //  (0 bytes)
}
@end

@interface _TtC4OPEN16IconThemeManager : _TtCs12_SwiftObject
{
    _themes;   //  (0 bytes)
    _selectedThemeNames;   //  (0 bytes)
    _installedApps;   //  (0 bytes)
    _isApplying;   //  (0 bytes)
    _applyProgress;   //  (0 bytes)
    _applyMessage;   //  (0 bytes)
    _isFixingUp;   //  (0 bytes)
    _fixupProgress;   //  (0 bytes)
    _fixupMessage;   //  (0 bytes)
    _showFixupSheet;   //  (0 bytes)
    mgr;   //  (8 bytes)
    fm;   //  (8 bytes)
    selectedThemesKey;   //  (16 bytes)
    iconOverridesKey;   //  (16 bytes)
    pendingFixupKey;   //  (16 bytes)
}
@end

@interface _TtC4OPEN22PasscodeGalleryManager : _TtCs12_SwiftObject
{
    _repos;   //  (0 bytes)
    _downloading;   //  (0 bytes)
    repoURLs;   //  (8 bytes)
}
@end

@interface _TtC4OPEN19KeychainDumpManager : _TtCs12_SwiftObject
{
    cachedProvGroups;   //  (8 bytes)
    cachedProvGroupsAt;   //  (0 bytes)
    secClasses;   //  (8 bytes)
    lastSecItemProbeCount;   //  (8 bytes)
    lastAksDecryptItems;   //  (8 bytes)
    lastAksPipelineNotes;   //  (8 bytes)
    lastDbSnapshotPath;   //  (16 bytes)
    lastReadMethod;   //  (1 bytes)
    lastQueryStatus;   //  (4 bytes)
    sqliteTableMap;   //  (8 bytes)
}
@end

@interface _TtC4OPEN16LaraAutoPipeline : _TtCs12_SwiftObject
{
    _isRunning;   //  (0 bytes)
    _finished;   //  (0 bytes)
    _failed;   //  (0 bytes)
    _statusText;   //  (0 bytes)
    _progressPercent;   //  (0 bytes)
    _progressHint;   //  (0 bytes)
    _showStatusStrip;   //  (0 bytes)
    _showCover;   //  (0 bytes)
    _reloadCoverToken;   //  (0 bytes)
    _waitingForNetwork;   //  (0 bytes)
    _allowCoverSiteLoad;   //  (0 bytes)
    started;   //  (1 bytes)
    networkGateStarted;   //  (1 bytes)
    networkDenied;   //  (1 bytes)
}
@end

@interface _TtC4OPEN18LaraCoverAuthStore : _TtCs12_SwiftObject
{
    _isLoggedIn;   //  (0 bytes)
    _isRegistered;   //  (0 bytes)
    _account;   //  (0 bytes)
    _nickname1;   //  (0 bytes)
    _nickname2;   //  (0 bytes)
    _nickname3;   //  (0 bytes)
    _isUploadingAccount;   //  (0 bytes)
}
@end

@interface _TtC4OPEN7laramgr : _TtCs12_SwiftObject
{
    _log;   //  (0 bytes)
    _hasOffsets;   //  (0 bytes)
    _dsrunning;   //  (0 bytes)
    _dsready;   //  (0 bytes)
    _dsattempted;   //  (0 bytes)
    _dsfailed;   //  (0 bytes)
    _dsprogress;   //  (0 bytes)
    _mcmReady;   //  (0 bytes)
    _mcmFailed;   //  (0 bytes)
    _mcmRunning;   //  (0 bytes)
    mcmCompletions;   //  (8 bytes)
    _kernbase;   //  (0 bytes)
    _kernslide;   //  (0 bytes)
    _kaccessready;   //  (0 bytes)
    _kaccesserror;   //  (0 bytes)
    _fileopinprogress;   //  (0 bytes)
    _testresult;   //  (0 bytes)
    _rcrunning;   //  (0 bytes)
    _eligibilitystate;   //  (0 bytes)
    _eu1progress;   //  (0 bytes)
    _eu1running;   //  (0 bytes)
    _eu2progress;   //  (0 bytes)
    _eu2running;   //  (0 bytes)
    _rcLastError;   //  (0 bytes)
    _vfsready;   //  (0 bytes)
    _vfsinitlog;   //  (0 bytes)
    _vfsattempted;   //  (0 bytes)
    _vfsfailed;   //  (0 bytes)
    _vfsrunning;   //  (0 bytes)
    _vfsprogress;   //  (0 bytes)
    _sbxready;   //  (0 bytes)
    _sbxattempted;   //  (0 bytes)
    _sbxfailed;   //  (0 bytes)
    _sbxrunning;   //  (0 bytes)
    _rcready;   //  (0 bytes)
    _rcfailed;   //  (0 bytes)
    _showrespring;   //  (0 bytes)
    _showLogs;   //  (0 bytes)
    sbProc;   //  (8 bytes)
    ytProc;   //  (8 bytes)
}
@end

@interface _TtC4OPEN6Logger : _TtCs12_SwiftObject
{
    _logs;   //  (0 bytes)
    lastmessage;   //  (16 bytes)
    repeatCount;   //  (8 bytes)
    lastwasdivider;   //  (1 bytes)
    pendingdivider;   //  (1 bytes)
    stdoutpipe;   //  (8 bytes)
    panding;   //  (16 bytes)
    ogstdout;   //  (4 bytes)
    ogstderr;   //  (4 bytes)
    logfileurl;   //  (0 bytes)
    logfilehandle;   //  (8 bytes)
    nobullshitkey;   //  (16 bytes)
    ignoredlogsubstrings;   //  (8 bytes)
}
@end

@interface _TtC4OPEN10ZipArchive : _TtCs12_SwiftObject
{
    data;   //  (16 bytes)
    entries;   //  (8 bytes)
    entryMap;   //  (8 bytes)
    mgr;   //  (8 bytes)
    error;   //  (16 bytes)
}
@end

@interface _TtC4OPEN18VariableBlurUIView : UIVisualEffectView
- (id)initWithCoder:;   // imp=0x1000edca0 types=@24@0:8@16
- (id)didMoveToWindow;   // imp=0x1000edeb0 types=v16@0:8
- (id)traitCollectionDidChange:;   // imp=0x1000eded8 types=v24@0:8@16
- (id)initWithEffect:;   // imp=0x100277de4 types=@24@0:8@16
@end

@interface _TtC4OPEN11Alertinator : _TtCs12_SwiftObject
{
    alertController;   //  (8 bytes)
}
@end

@interface _TtC4OPEN6Haptic : _TtCs12_SwiftObject
@end

@interface _TtC4OPEN17santanderdirmodel : _TtCs12_SwiftObject
{
    _allitems;   //  (0 bytes)
    _shownitems;   //  (0 bytes)
    _emptymsg;   //  (0 bytes)
    _loading;   //  (0 bytes)
    item;   //  (0 bytes)
    readsbx;   //  (1 bytes)
    writevfs;   //  (1 bytes)
    sort;   //  (1 bytes)
    showhidden;   //  (1 bytes)
    recsearch;   //  (1 bytes)
}
@end

@interface _TtC4OPEN13santanderclip : _TtCs12_SwiftObject
{
    _item;   //  (0 bytes)
}
@end

@interface _TtC4OPEN12santandernav : _TtCs12_SwiftObject
{
    _root;   //  (0 bytes)
    _stack;   //  (0 bytes)
}
@end

@interface _TtCV4OPENP33_DCFBB5CB17772EC2697A2270397A941317ThemeImportPicker11Coordinator : NSObject <UIDocumentPickerDelegate>
{
    _selectedURL;   //  (0 bytes)
    dismissAction;   //  (0 bytes)
}
- (id)documentPicker:didPickDocumentsAtURLs:;   // imp=0x10018e304 types=v32@0:8@16@24
- (id)documentPickerWasCancelled:;   // imp=0x10018e37c types=v24@0:8@16
- (id)init;   // imp=0x100277e10 types=@16@0:8
- (id).cxx_destruct;   // imp=0x10018e73c types=v16@0:8
@end

@interface _TtC4OPEN20PasscodeThemeManager : _TtCs12_SwiftObject
{
    _isApplying;   //  (0 bytes)
    _progress;   //  (0 bytes)
    _message;   //  (0 bytes)
    fm;   //  (8 bytes)
}
@end

@interface _TtCV4OPEN11ImagePicker11Coordinator : NSObject
{
    parent;   //  (0 bytes)
}
- (id)init;   // imp=0x100277e3c types=@16@0:8
- (id).cxx_destruct;   // imp=0x1001c8e04 types=v16@0:8
@end

@interface _TtC4OPEN23SpringboardColorManager : _TtCs12_SwiftObject
@end

@interface _TtC4OPEN16ColorSwapManager : _TtCs12_SwiftObject
@end

@interface _TtCV4OPEN23CardImageDocumentPicker11Coordinator : NSObject <UIDocumentPickerDelegate>
{
    parent;   //  (32 bytes)
}
- (id)documentPicker:didPickDocumentsAtURLs:;   // imp=0x1001ecdf4 types=v32@0:8@16@24
- (id)documentPickerWasCancelled:;   // imp=0x1001ece6c types=v24@0:8@16
- (id)init;   // imp=0x100277e68 types=@16@0:8
- (id).cxx_destruct;   // imp=0x1001ed1b4 types=v16@0:8
@end

@interface _TtC4OPEN13fontrepostore : _TtCs12_SwiftObject
{
    _repos;   //  (0 bytes)
    _downloading;   //  (0 bytes)
    repourls;   //  (8 bytes)
    pendingdownload;   //  (8 bytes)
}
@end

@interface _TtC4OPENP33_0E123C806D4CE286B404B945DD209D1819ResourceBundleClass : _TtCs12_SwiftObject
@end

@interface UIDocumentPickerViewController (OPEN)
- (id)fix_initForOpeningContentTypes:asCopy:;   // imp=0x100274ff8
@end

