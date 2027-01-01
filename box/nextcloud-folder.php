<?php
// Nextcloud's public folder, "Shared files". Run as the web server's user:
//   php nextcloud-folder.php <Nextcloud's folder> on|off
// "on" makes what's missing, and leaves the rest alone:
// - an account of its own ("shared-files-owner") that owns the folder, so the folder stays when a person's account goes.
//   Nobody signs in with it: its password is random, and isn't written down anywhere. The name has to be different from
//   the link's, since Nextcloud refuses links that have the name of an account.
// - a group, "Shared files". Its members, and admins, have the folder in Nextcloud and can change what's in it.
// - a public link that anyone can read from and nobody can write to, always at /s/shared-files.
// "off" takes the public link away. The files, the account, and the group stay.
// Prints a line for each thing that it changed.

use OCP\Constants;
use OCP\Files\Folder;
use OCP\Files\IRootFolder;
use OCP\IGroupManager;
use OCP\IUserManager;
use OCP\Security\ISecureRandom;
use OCP\Server;
use OCP\Share\IManager;
use OCP\Share\IShare;

const NAME = 'shared-files'; // the link and the group
const OWNER = 'shared-files-owner';
const TITLE = 'Shared files';

if ($argc !== 3 || !in_array($argv[2], ['on', 'off'], true)) {
    fwrite(STDERR, "usage: php nextcloud-folder.php <Nextcloud's folder> on|off\n");
    exit(2);
}
require_once $argv[1] . '/lib/base.php';
\OC_App::loadApps();

$users = Server::get(IUserManager::class);
$groups = Server::get(IGroupManager::class);
$shares = Server::get(IManager::class);
$owner = $users->get(OWNER);

if ($argv[2] === 'off') {
    if ($owner !== null) {
        foreach ($shares->getSharesBy(OWNER, IShare::TYPE_LINK, null, false, -1) as $share) {
            if ($share->getToken() === NAME) {
                $shares->deleteShare($share);
                echo "took the folder's public link away\n";
            }
        }
    }
    exit(0);
}

if (!$shares->shareApiEnabled() || !$shares->shareApiAllowLinks()) {
    fwrite(STDERR, "Nextcloud's settings don't allow public links (Administration settings > Sharing).\n");
    exit(1);
}
if ($owner === null) {
    $owner = $users->createUser(OWNER, Server::get(ISecureRandom::class)->generate(40) . 'aA1!');
    $owner->setDisplayName(TITLE);
    echo "made the account that owns the folder\n";
}
$group = $groups->get(NAME);
if ($group === null) {
    $group = $groups->createGroup(NAME);
    $group->setDisplayName(TITLE);
    echo "made the group \"" . TITLE . "\", for people who can change what's in the folder\n";
}
$home = Server::get(IRootFolder::class)->getUserFolder(OWNER);
if (!$home->nodeExists(TITLE)) {
    $home->newFolder(TITLE);
    echo "made the folder\n";
}
$folder = $home->get(TITLE);
if (!$folder instanceof Folder) {
    fwrite(STDERR, TITLE . " is there, but it isn't a folder.\n");
    exit(1);
}

// The public link. Its permissions are set again each time, so nobody can leave it open for writing by mistake.
$link = null;
foreach ($shares->getSharesBy(OWNER, IShare::TYPE_LINK, $folder, false, -1) as $share) {
    if ($share->getToken() === NAME) {
        $link = $share;
    }
}
if ($link === null) {
    $link = $shares->newShare();
    $link->setNode($folder)->setShareType(IShare::TYPE_LINK)->setSharedBy(OWNER)->setPermissions(Constants::PERMISSION_READ);
    $link->setLabel(TITLE);
    $link = $shares->createShare($link);
    $link->setToken(NAME);
    $shares->updateShare($link);
    echo "made its public link\n";
} elseif (($link->getPermissions() & ~Constants::PERMISSION_SHARE) !== Constants::PERMISSION_READ) {
    $link->setPermissions(Constants::PERMISSION_READ);
    $shares->updateShare($link);
    echo "made its public link read-only again\n";
}

// The groups that can change it. Not "share", so it isn't passed on by mistake.
$edit = Constants::PERMISSION_ALL & ~Constants::PERMISSION_SHARE;
$have = array_map(fn (IShare $share) => $share->getSharedWith(), $shares->getSharesBy(OWNER, IShare::TYPE_GROUP, $folder, false, -1));
foreach (['admin', NAME] as $gid) {
    if ($groups->groupExists($gid) && !in_array($gid, $have, true)) {
        $share = $shares->newShare();
        $share->setNode($folder)->setShareType(IShare::TYPE_GROUP)->setSharedBy(OWNER)->setSharedWith($gid)->setPermissions($edit);
        $shares->createShare($share);
        echo $gid === 'admin' ? "shared it with admins\n" : "shared it with the group\n";
    }
}
