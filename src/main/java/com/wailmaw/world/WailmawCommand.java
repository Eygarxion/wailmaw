package com.wailmaw.world;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.wailmaw.entity.WailmawEntity;
import com.wailmaw.entity.WailmawState;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;

public final class WailmawCommand {

    private WailmawCommand() {}

    public static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
        dispatcher.register(
            Commands.literal("wailmaw")
                .requires(source -> source.hasPermission(Commands.LEVEL_GAMEMASTERS))
                .then(Commands.literal("summon").executes(c -> summon(c, false)))
                .then(Commands.literal("stalk").executes(c -> summon(c, true)))
                .then(Commands.literal("attack").executes(WailmawCommand::hunt))
                .then(Commands.literal("dismiss").executes(WailmawCommand::dismiss))
        );
    }

    private static int summon(CommandContext<CommandSourceStack> c, boolean atTree) throws CommandSyntaxException {
        ServerPlayer p = c.getSource().getPlayerOrException();
        ServerLevel level = c.getSource().getLevel();
        if (!NightDirector.isNight(level)) {
            c.getSource().sendFailure(Component.translatable("commands.wailmaw.day"));
            return 0;
        }
        WailmawEntity w = NightDirector.nearest(level, p, 128);
        boolean ok = w != null ? !atTree || w.stalkNow(level, p) : NightDirector.arrive(level, p, atTree) != null;
        if (!ok) {
            c.getSource().sendFailure(Component.translatable("commands.wailmaw.no_tree"));
            return 0;
        }
        c.getSource().sendSuccess(() -> Component.translatable("commands.wailmaw.arrived"), true);
        return 1;
    }

    private static int hunt(CommandContext<CommandSourceStack> c) throws CommandSyntaxException {
        ServerPlayer p = c.getSource().getPlayerOrException();
        WailmawEntity w = NightDirector.nearest(c.getSource().getLevel(), p, 128);
        if (w == null) {
            c.getSource().sendFailure(Component.translatable("commands.wailmaw.none"));
            return 0;
        }
        w.huntNow(c.getSource().getLevel(), p);
        return 1;
    }

    private static int dismiss(CommandContext<CommandSourceStack> c) throws CommandSyntaxException {
        ServerPlayer p = c.getSource().getPlayerOrException();
        WailmawEntity w = NightDirector.nearest(c.getSource().getLevel(), p, 128);
        if (w == null) {
            c.getSource().sendFailure(Component.translatable("commands.wailmaw.none"));
            return 0;
        }
        w.forceState(WailmawState.DAWN);
        return 1;
    }
}
