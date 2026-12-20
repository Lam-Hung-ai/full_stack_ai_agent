"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { UsersIcon } from "lucide-react";
import {
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar";
import { useSharedWithMe } from "../hooks/use-participants";

/**
 * Chats other members invited the user into, whatever workspace is open.
 * Hidden while there are none.
 */
export function SharedWithMeSection() {
  const shared = useSharedWithMe();
  const pathname = usePathname();
  const { isMobile, setOpenMobile } = useSidebar();
  const chats = shared.data?.data ?? [];
  if (chats.length === 0) return null;

  return (
    <SidebarGroup className="py-1">
      <SidebarGroupLabel>Được chia sẻ với tôi</SidebarGroupLabel>
      <SidebarGroupContent>
        <SidebarMenu>
          {chats.map((chat) => {
            const href = `/c/${chat.id}`;
            const active = pathname === href;
            return (
              <SidebarMenuItem key={chat.id}>
                <SidebarMenuButton
                  asChild
                  isActive={active}
                  title={`${chat.title} (của ${chat.owner.display_name})`}
                >
                  <Link
                    aria-current={active ? "page" : undefined}
                    href={href}
                    onClick={() => isMobile && setOpenMobile(false)}
                  >
                    <UsersIcon className="text-muted-foreground" />
                    <span>{chat.title}</span>
                  </Link>
                </SidebarMenuButton>
              </SidebarMenuItem>
            );
          })}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  );
}
