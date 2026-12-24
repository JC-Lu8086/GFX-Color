#import <Cocoa/Cocoa.h>
@interface ProfileLink : NSObject
+ (void)showProfile:(id)sender;
@end
@implementation ProfileLink
+ (void)showProfile:(id)sender {
    [NSWorkspace.sharedWorkspace openURL:[NSURL URLWithString:@"https://www.rednote.com/user/profile/61bc9e3100000000210283c0"]];
}
@end
int main(int argc, const char *argv[]) {
  @autoreleasepool {
    NSApplication *app = NSApplication.sharedApplication;
    [app setActivationPolicy:NSApplicationActivationPolicyRegular];
    [app finishLaunching];
    [app activateIgnoringOtherApps:YES];
    NSOpenPanel *pick = NSOpenPanel.openPanel;
    pick.title=@"GFX Color 2";
    pick.message=@"选择 GFX 100 / 100S 原片，可多选。下方可选机型、输出格式和白平衡。";
    pick.prompt=@"选择原片";
    pick.allowsMultipleSelection=YES;
    pick.allowedFileTypes=@[@"raf",@"RAF"];
    NSView *box=[[NSView alloc] initWithFrame:NSMakeRect(0,0,450,154)];
    NSPopUpButton *mode=[[NSPopUpButton alloc] initWithFrame:NSMakeRect(8,83,434,28) pullsDown:NO];
    [mode addItemsWithTitles:@[@"X2D II 100C",@"X1D",@"两种机型"]];
    NSPopUpButton *format=[[NSPopUpButton alloc] initWithFrame:NSMakeRect(8,47,434,28) pullsDown:NO];
    [format addItemsWithTitles:@[@"3FR   ·   请用 Phocus 解码",@"16 位 TIFF   ·   直出近似色彩",@"3FR + 直出 TIFF"]];
    NSButton *credit=[NSButton buttonWithTitle:@"FUJIRaw Bridge 原作者：HippsZ  ·  小红书主页 ↗" target:[ProfileLink class] action:@selector(showProfile:)];
    credit.bordered=NO;
    credit.contentTintColor=NSColor.linkColor;
    credit.alignment=NSTextAlignmentLeft;
    credit.frame=NSMakeRect(12,116,426,28);
    credit.toolTip=@"在浏览器中打开 HippsZ 的小红书主页";
    [box addSubview:credit];
    [box addSubview:format];
    NSButton *studio=[NSButton checkboxWithTitle:@"使用样片测试棚白平衡（普通照片请留空）" target:nil action:nil];
    studio.frame=NSMakeRect(12,12,420,26);
    [box addSubview:mode]; [box addSubview:studio];
    pick.accessoryView=box;pick.accessoryViewDisclosed=YES;
    if ([pick runModal]!=NSModalResponseOK) return 0;
    NSArray<NSURL *> *files=[pick.URLs copy];
    NSString *target=@[@"X2D2",@"X1D",@"both"][mode.indexOfSelectedItem];
    NSString *fmt=@[@"raw",@"tiff",@"both"][format.indexOfSelectedItem];
    BOOL fixedWB=studio.state==NSControlStateValueOn;
    NSOpenPanel *folder=NSOpenPanel.openPanel;
    folder.message=@"选择输出文件夹。同名文件自动编号，原片保留。";
    folder.prompt=@"开始转换";
    folder.canChooseDirectories=YES; folder.canChooseFiles=NO; folder.canCreateDirectories=YES;
    folder.directoryURL=files.firstObject.URLByDeletingLastPathComponent;
    if ([folder runModal]!=NSModalResponseOK) return 0;
    NSURL *dest=folder.URL;
    NSMutableArray *args=[NSMutableArray arrayWithArray:@[@"bridge.py",@"--target",target,@"--format",fmt,@"-o",dest.path]];
    if (fixedWB) [args addObject:@"--studio"];
    [args addObject:@"--"];
    for (NSURL *file in files) [args addObject:file.path];
    NSTask *task=[NSTask new];
    task.executableURL=[NSURL fileURLWithPath:@"/usr/bin/python3"];
    task.arguments=args;
    NSError *error=nil;
    if (![task launchAndReturnError:&error]) {
      [[NSAlert alertWithError:error] runModal];return 1;
    }
    NSAlert *progress=[NSAlert new];
    progress.messageText=@"正在转换并检查输出文件";
    progress.informativeText=[NSString stringWithFormat:@"已选择 %lu 张原片。进度会显示在终端中。",(unsigned long)files.count];
    NSProgressIndicator *bar=[[NSProgressIndicator alloc] initWithFrame:NSMakeRect(0,0,320,20)];
    bar.indeterminate=YES;[bar startAnimation:nil];
    progress.accessoryView=bar;
    [progress addButtonWithTitle:@"隐藏进度"];
    task.terminationHandler=^(NSTask *finished){
      dispatch_async(dispatch_get_main_queue(), ^{
        if (app.modalWindow==progress.window) [app stopModal];
      });
    };
    if (task.running) [progress runModal];
    [progress.window orderOut:nil];
    [task waitUntilExit];
    NSAlert *done=[NSAlert new];
    done.messageText=task.terminationStatus?@"部分转换失败，请检查终端信息。":@"转换和文件检查已完成";
    done.informativeText=dest.path;
    [done addButtonWithTitle:@"打开文件夹"]; [done addButtonWithTitle:@"关闭"];
    if ([done runModal]==NSAlertFirstButtonReturn) [NSWorkspace.sharedWorkspace openURL:dest];
    return task.terminationStatus;
  }
}
